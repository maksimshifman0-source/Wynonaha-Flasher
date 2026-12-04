import sys, re
P = 'app/main.py'
s = open(P, encoding='utf-8').read()

OLD1 = "    def create_custom_tab(self):\n"
NEW1 = ("    def create_custom_tab(self):\n"
        "        if not getattr(self, \"is_dev\", False):\n"
        "            self.custom_tab_index = -1\n"
        "            return\n")
n1 = s.count(OLD1)
assert n1 == 1, 'nachalo metoda: %d' % n1
s = s.replace(OLD1, NEW1, 1)

OLD2 = '        self.custom_tab_index = self.tabs.addTab(tab, "Кастом")\n        self.update_preview()\n'
NEW2 = ('        self.custom_tab_index = self.tabs.addTab(tab, "Кастом")\n'
        '        self.custom_tab_built = True\n'
        '        self.update_preview()\n')
n2 = s.count(OLD2)
assert n2 == 1, 'hvost metoda: %d' % n2
s = s.replace(OLD2, NEW2, 1)

m = re.search(r'(    def update_preview\(self[^\n]*\n)', s)
assert m, 'update_preview not found'
guard = "        if not getattr(self, \"custom_tab_built\", False):\n            return\n"
s = s[:m.end()] + guard + s[m.end():]

compile(s, P, 'exec')
open(P, 'w', encoding='utf-8').write(s)
print('PATCH OK')
