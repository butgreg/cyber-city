"""Tag allocation helper: makes pyrung tags and records their CLICK addresses as it goes.

Every program in this folder builds its tags through an Alloc, so each tag gets one CLICK
address and the TagMap (and the nickname CSV exported from it) is built in one place.
"""

from __future__ import annotations

from pyrung import Bool, BoolBlock, Dint, Int, IntBlock, Real, Timer, Counter
from pyrung.click import ClickBlocks, TagMap


class Alloc:
    def __init__(self, prefix: str = ""):
        (self.x, self.y, self.c, self.t, self.ct, self.sc, self.ds, self.dd, self.dh, self.df,
         *_rest) = ClickBlocks()
        self.td = _rest[4]
        self.ctd = _rest[5]
        self.prefix = prefix
        self.entries: dict = {}
        self.next = {"C": 1, "DS": 3001, "DF": 11, "DD": 1, "T": 1, "CT": 1}
        self.used: set[str] = set()

    def _name(self, name: str) -> str:
        return self.prefix + name

    def _take(self, bank: str, addr: int | None) -> int:
        if addr is None:
            addr = self.next[bank]
            while f"{bank}{addr}" in self.used:
                addr += 1
            self.next[bank] = addr + 1
        key = f"{bank}{addr}"
        if key in self.used:
            raise ValueError(f"{key} used twice")
        self.used.add(key)
        return addr

    # --- physical I/O
    def input(self, addr: int, name: str, comment: str = ""):
        tag = Bool(self._name(name), comment=comment)
        self._take("X", addr)
        self.entries[tag] = self.x[addr]
        return tag

    def output(self, addr: int, name: str, comment: str = ""):
        tag = Bool(self._name(name), comment=comment)
        self._take("Y", addr)
        self.entries[tag] = self.y[addr]
        return tag

    # --- memory
    def bit(self, name: str, comment: str = "", addr: int | None = None, default=None):
        tag = Bool(self._name(name), comment=comment, default=default)
        self.entries[tag] = self.c[self._take("C", addr)]
        return tag

    def bits(self, name: str, n: int, addr: int, comment: str = ""):
        blk = BoolBlock(1, n, name=self._name(name))
        for i in range(n):
            self._take("C", addr + i)
        self.entries[blk] = self.c.select(addr, addr + n - 1)
        return blk

    def int_(self, name: str, comment: str = "", addr: int | None = None, default=None,
             retentive: bool = False):
        tag = Int(self._name(name), comment=comment, default=default, retentive=retentive)
        self.entries[tag] = self.ds[self._take("DS", addr)]
        return tag

    def ints(self, name: str, first: int, last: int, addr: int, retentive: bool = True):
        blk = IntBlock(first, last, name=self._name(name), retentive=retentive)
        for i in range(last - first + 1):
            self._take("DS", addr + i)
        self.entries[blk] = self.ds.select(addr, addr + last - first)
        return blk

    def dint(self, name: str, comment: str = "", retentive: bool = False):
        tag = Dint(self._name(name), comment=comment, retentive=retentive)
        self.entries[tag] = self.dd[self._take("DD", None)]
        return tag

    def real(self, name: str, comment: str = "", addr: int | None = None, default=None,
             retentive: bool = False):
        tag = Real(self._name(name), comment=comment, default=default, retentive=retentive)
        self.entries[tag] = self.df[self._take("DF", addr)]
        return tag

    def timer(self, name: str):
        tmr = Timer.clone(self._name(name))[1]
        n = self._take("T", None)
        self.entries[tmr.Done] = self.t[n]
        self.entries[tmr.Acc] = self.td[n]
        return tmr

    def counter(self, name: str):
        cnt = Counter.clone(self._name(name))[1]
        n = self._take("CT", None)
        self.entries[cnt.Done] = self.ct[n]
        self.entries[cnt.Acc] = self.ctd[n]
        return cnt

    def tagmap(self) -> TagMap:
        return TagMap(self.entries)
