package org.kivy.android;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.usb.*;
import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Process;
import android.util.Log;
import com.hoho.android.usbserial.driver.*;
import org.json.*;
import java.io.*;
import java.util.UUID;

/** Same-process bridge for the Qt Python runtime. Never listen on a network port. */
final class UsbHost {
    private final Context app;
    private final UsbManager manager;
    private final LocalServerSocket server;

    static void start(PythonActivity activity) {
        try {
            String name = "wynonaha-" + UUID.randomUUID();
            UsbHost host = new UsbHost(activity.getApplicationContext(), name);
            activity.setEnvironmentVariable("WYNONAHA_USB", name);
            new Thread(host::serve, "USB host").start();
        } catch (Exception e) {
            Log.e("USB", "Host unavailable", e);
        }
    }

    private UsbHost(Context context, String name) throws IOException {
        app = context;
        manager = (UsbManager) app.getSystemService(Context.USB_SERVICE);
        server = new LocalServerSocket(name);
    }

    private void serve() {
        while (true) {
            try {
                LocalSocket socket = server.accept();
                new Thread(() -> handle(socket), "USB request").start();
            } catch (IOException e) {
                Log.e("USB", "Listener stopped", e);
                return;
            }
        }
    }

    private void handle(LocalSocket socket) {
        try (LocalSocket client = socket) {
            if (client.getPeerCredentials().getPid() != Process.myPid()) return;
            client.setSoTimeout(3000);
            DataInputStream in = new DataInputStream(client.getInputStream());
            DataOutputStream out = new DataOutputStream(client.getOutputStream());
            int request = in.readUnsignedByte();
            if (request == 'W') {
                // A browser-owned Custom Tab keeps login and cookies out of Qt.
                String url = in.readUTF();
                Intent tab = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url));
                android.os.Bundle extras = new android.os.Bundle();
                extras.putBinder("android.support.customtabs.extra.SESSION", null);
                tab.putExtras(extras);
                tab.putExtra("android.support.customtabs.extra.TITLE_VISIBILITY", 1);
                PythonActivity.mActivity.startActivity(tab);
                out.writeByte(1);
                return;
            }
            if (request == 'L') {
                JSONObject result = new JSONObject();
                JSONArray devices = new JSONArray();
                boolean host = manager != null && app.getPackageManager()
                    .hasSystemFeature(PackageManager.FEATURE_USB_HOST);
                if (host) {
                    for (UsbDevice device : manager.getDeviceList().values()) {
                        UsbSerialDriver driver = UsbSerialProber.getDefaultProber().probeDevice(device);
                        devices.put(new JSONObject().put("id", device.getDeviceId())
                            .put("vid", device.getVendorId()).put("pid", device.getProductId())
                            .put("access", manager.hasPermission(device))
                            .put("driver", driver == null ? "" : driver.getClass().getSimpleName()));
                    }
                }
                out.writeBytes(result.put("host", host).put("devices", devices).toString());
                return;
            }
            int id = in.readInt();
            for (UsbDevice device : manager.getDeviceList().values()) {
                if (device.getDeviceId() != id) continue;
                UsbSerialDriver driver = UsbSerialProber.getDefaultProber().probeDevice(device);
                if (driver == null || driver.getPorts().isEmpty()) return;
                if (request == 'P') {
                    if (!manager.hasPermission(device)) {
                        Intent intent = new Intent(app.getPackageName() + ".USB_PERMISSION")
                            .setPackage(app.getPackageName());
                        manager.requestPermission(device, PendingIntent.getBroadcast(app, id,
                            intent, PendingIntent.FLAG_IMMUTABLE));
                    }
                    out.writeByte(1);
                } else if ((request == 'M' || request == 'V') && manager.hasPermission(device)) {
                    boolean nativeView = request == 'V' && device.getVendorId() == 0x303a
                        && device.getProductId() == 0x1001;
                    monitor(driver.getPorts().get(0), device, in, out, nativeView);
                }
                return;
            }
        } catch (Exception e) {
            Log.w("USB", "Request failed", e);
        }
    }

    private void monitor(UsbSerialPort port, UsbDevice device, DataInputStream in,
                         DataOutputStream out, boolean nativeView) throws IOException {
        int baud = in.readInt();
        UsbDeviceConnection connection = manager.openDevice(device);
        if (connection == null) {
            if (nativeView) out.writeByte(2);
            return;
        }
        try {
            // Let the CDC driver claim both interfaces, including kernel-bound data.
            try {
                port.open(connection);
            } catch (IOException | RuntimeException e) {
                if (nativeView) out.writeByte(3);
                throw e;
            }
            // Native USB Serial/JTAG monitoring needs no UART line configuration.
            if (!nativeView) {
                port.setParameters(baud, 8, UsbSerialPort.STOPBITS_1, UsbSerialPort.PARITY_NONE);
            }
            out.writeByte(1);
            byte[] data = new byte[16384];
            // One bounded exchange per poll. EOF or timeout releases the port.
            while (true) {
                int size = in.readInt();
                if (size < 0 || size > 65536) return;
                if (size > 0) {
                    byte[] message = new byte[size];
                    in.readFully(message);
                    port.write(message, 500);
                }
                int count = port.read(data, 100);
                out.writeInt(count);
                out.write(data, 0, count);
            }
        } finally {
            if (port.isOpen()) port.close();
            else connection.close();
        }
    }
}
