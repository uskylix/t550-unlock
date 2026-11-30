#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
t550.py - Unlock + config u-boot env cho FPT Play Box T550 (Amlogic S905X2)
qua kenh "burn mode" 1b8e:c003 (khong can BROM, khong can UART).

Dung:
    python t550.py unlock          # unlock bootloader (lock + oemlock)
    python t550.py verify          # doc env, in ra lock/oemlock/bootcmd
    python t550.py boot usb        # uu tien boot Armbian tren USB
    python t550.py boot emmc       # uu tien boot Armbian tren eMMC
    python t550.py boot android    # tra ve boot Android goc
    python t550.py dump            # luu env ra env.bin (debug)

Truoc khi chay: RUT adapter 12V, cam cap USB (cong OTG) vao PC.
Script se doi thiet bi xuat hien (1-2 giay dau sau khi cap dien).
"""
import os
import sys
import time
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
WINLIB = os.path.join(HERE, "winlib")
VID, PID = 0x1B8E, 0xC003
ENV_SIZE = 0x10000          # 64 KB (partition env that su chiem 8 MB nhung chi dung 64 KB)
MAX_CMD = 110               # c003 cat cut lenh dai hon ~120 ky tu

# ---------------------------------------------------------------- usb backend
if os.path.isdir(WINLIB):
    sys.path.insert(0, WINLIB)
try:
    import usb.core
    import usb.util
    import usb.backend.libusb1 as _libusb1
except ImportError:
    print("[!] Thieu pyusb.  Chay:  pip install pyusb")
    sys.exit(1)


def backend():
    if os.name == "nt":
        dll = os.path.join(WINLIB, "libusb-1.0.dll")
        if os.path.exists(dll):
            return _libusb1.get_backend(find_library=lambda x: dll)
    return _libusb1.get_backend()


BACKEND = backend()


def log(msg):
    print("    " + msg, flush=True)


def find_device(wait=60.0):
    """Doi thiet bi 1b8e:c003 xuat hien (sau khi cam cap USB)."""
    t0 = time.time()
    while time.time() - t0 < wait:
        d = usb.core.find(idVendor=VID, idProduct=PID, backend=BACKEND)
        if d is not None:
            return d
        time.sleep(0.3)
    return None


def open_dev(d):
    try:
        d.set_configuration(1)
    except Exception:
        pass
    time.sleep(0.25)
    try:
        usb.util.claim_interface(d, 0)
    except Exception:
        pass
    time.sleep(0.05)
    return d


# ---------------------------------------------------------------- lenh u-boot
def send(cmd, wait=60.0, quiet=False):
    """Gui 1 lenh u-boot (co the noi nhieu lenh bang ';')."""
    if len(cmd) > MAX_CMD and not quiet:
        log("CANH BAO: lenh %d ky tu, co the bi cat cut (> %d)" % (len(cmd), MAX_CMD))
    d = find_device(wait)
    if d is None:
        return None
    open_dev(d)
    try:
        d.ctrl_transfer(0x40, 0x34, 0, 2, (cmd + "\0").encode(), timeout=4000)
        out = b""
        t0 = time.time()
        while time.time() - t0 < 4:
            try:
                c = bytes(d.read(0x81, 512, timeout=600))
            except Exception:
                c = b""
            if not c:
                if out:
                    break
                time.sleep(0.1)
                continue
            out += c
        return out.split(b"\0")[0].decode("utf-8", "replace").strip()
    except Exception as e:
        log("LOI gui lenh: %s %s" % (type(e).__name__, str(e)[:60]))
        return None
    finally:
        try:
            usb.util.dispose_resources(d)
        except Exception:
            pass


def run_chain(cmds, wait=60.0):
    """Gui nhieu lenh, moi lenh 1 phien (an toan voi gioi han do dai)."""
    for cmd in cmds:
        r = send(cmd, wait=wait)
        if r is None:
            return False
        log("%-72s -> %s" % (cmd[:72], r if r else "(khong tra loi)"))
    return True


# ---------------------------------------------------------------- doc env
def read_env(wait=60.0):
    d = find_device(wait)
    if d is None:
        return None
    open_dev(d)
    try:
        d.ctrl_transfer(0x40, 0x34, 0, 2, ("upload store env normal 0x%x" % ENV_SIZE + "\0").encode(), timeout=4000)
        rep = bytes(d.read(0x81, 512, timeout=1500))
        tag = rep.split(b"\0")[0].decode("utf-8", "replace")
        if not tag.startswith("success"):
            log("upload env: %r" % tag)
            return None
        d.ctrl_transfer(0xC0, 0x33, ENV_SIZE, ENV_SIZE // 0x1000,
                        struct.pack("<IIII", 0, ENV_SIZE, 0, 0), timeout=4000)
        cfg = d.get_active_configuration()
        intf = cfg[(0, 0)]
        epin = usb.util.find_descriptor(
            intf, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN)
        data = b""
        while len(data) < ENV_SIZE:
            try:
                c = bytes(epin.read(ENV_SIZE - len(data), timeout=3000))
            except Exception:
                c = b""
            if not c:
                break
            data += c
        return data if len(data) == ENV_SIZE else None
    except Exception as e:
        log("LOI doc env: %s %s" % (type(e).__name__, str(e)[:60]))
        return None
    finally:
        try:
            usb.util.dispose_resources(d)
        except Exception:
            pass


def env_keys(data):
    body = data[4:4 + 0xFFFC]
    txt = body.split(b"\x00\x00")[0].decode("utf-8", "replace")
    out = {}
    for kv in txt.split("\x00"):
        if "=" in kv:
            k, v = kv.split("=", 1)
            out[k] = v
    return out


# ---------------------------------------------------------------- cac lenh cao cap
UNLOCK_CMD = "setenv lock 10000000; setenv oemlock unlock; saveenv"

BOOT = {
    # u-boot danh so: eMMC = mmc 1 (tren T550), USB = usb 0
    "usb": [
        "setenv start_autoscript 'usb start; fatload usb 0 ${loadaddr} s905_autoscript; autoscr ${loadaddr}'",
        "setenv bootcmd 'run start_autoscript; run storeboot'",
        "saveenv",
    ],
    "emmc": [
        "setenv se 'fatload mmc 1 ${loadaddr} emmc_autoscript; autoscr ${loadaddr}'",
        "setenv bootcmd 'run se; run storeboot'",
        "saveenv",
    ],
    "android": [
        "setenv bootcmd 'run storeboot'",
        "saveenv",
    ],
}


def cmd_unlock():
    print("[1/3] Gui lenh unlock ...")
    r = send(UNLOCK_CMD)
    print("      ->", r or "(khong co tra loi)")
    if not r or not r.startswith("success"):
        print("[!] Khong thay 1b8e:c003. Kiem tra: da rut adapter 12V? da cam cap USB?")
        print("    Tren Windows can cai driver libusb/WinUSB cho 1b8e:c003 (xem README).")
        return 1
    print("[2/3] Doc lai env de kiem tra ...")
    data = read_env(wait=10)
    if not data:
        print("[!] Khong doc lai duoc env (thiet bi da chuyen sang fastboot?). Chay:  python t550.py verify")
        return 0
    env = env_keys(data)
    print("[3/3] Ket qua trong flash:")
    print("      lock    = %s   (dung phai la 10000000)" % env.get("lock", "?"))
    print("      oemlock = %s   (dung phai la unlock)" % env.get("oemlock", "?"))
    if env.get("lock") == "10000000" and env.get("oemlock") == "unlock":
        print("\n>>> UNLOCK THANH CONG. Rut cap USB, cam adapter 12V, doi ~30s.")
        print("    Kiem tra bang fastboot: getvar:unlocked  ->  OKAYyes")
        return 0
    print("\n[!] Chua dung. Xem lai phan LOI THUONG GAP trong README.")
    return 1


def cmd_verify():
    print("Doc env ...")
    data = read_env()
    if not data:
        print("[!] Khong doc duoc env.")
        return 1
    env = env_keys(data)
    for k in ("lock", "oemlock", "disableunlock", "bootcmd", "start_autoscript", "se", "bootdelay"):
        print("  %-18s = %s" % (k, env.get(k, "(khong co)")))
    return 0


def cmd_boot(which):
    which = (which or "usb").lower()
    if which not in BOOT:
        print("Chon: usb | emmc | android")
        return 1
    print("Set boot = %s ..." % which)
    ok = run_chain(BOOT[which])
    if not ok:
        print("[!] Khong thay thiet bi 1b8e:c003.")
        return 1
    print(">>> Xong. Rut cap USB, cam adapter 12V de boot.")
    return 0


def cmd_dump():
    data = read_env()
    if not data:
        print("[!] Khong doc duoc env.")
        return 1
    p = os.path.join(HERE, "env.bin")
    open(p, "wb").write(data)
    print("Da luu %s (%d byte, crc header %s)" % (p, len(data), data[:4].hex()))
    return 0


def usage():
    print(__doc__)


def main():
    if len(sys.argv) < 2:
        usage()
        return 0
    a = sys.argv[1].lower()
    if a in ("unlock", "-u"):
        return cmd_unlock()
    if a in ("verify", "-v"):
        return cmd_verify()
    if a in ("boot", "-b"):
        return cmd_boot(sys.argv[2] if len(sys.argv) > 2 else "usb")
    if a in ("dump", "-d"):
        return cmd_dump()
    usage()
    return 0


if __name__ == "__main__":
    sys.exit(main())
