# Unlock bootloader + cài Armbian cho FPT Play Box T550

**Box:** FPT Play Box T550 — Amlogic **S905X2**, 2 GB RAM / 16 GB eMMC, WiFi Broadcom AP6398S, LAN 100 Mbit (PHY nội bộ / RMII).
**Không cần:** BROM, UART, đục lỗ, đầu đọc thẻ, tiền.
**Cần:** 1 USB stick ≥ 8 GB, 1 cáp USB (cổng OTG của box → PC), adapter 12 V, dây LAN.
**Thông báo:** Có thể nó sẽ không hoạt động ở FPT Playbox+ T550 của bạn. Nếu nó hỏng, chúng mình không chịu trách nhiệm!

Cách làm: box có sẵn **"burn mode"** `1b8e:c003` ngay khi cấp điện. Ở chế độ này u-boot cho phép chạy lệnh và **đọc/ghi phân vùng `env`** — mà `env` chứa đúng 2 biến quyết định khoá/mở bootloader. Sửa 2 biến đó là xong, không cần đụng tới BROM.

---

## 0. Chuẩn bị trên Windows

```bat
pip install pyusb
```

**Driver (bắt buộc):** Windows phải gán driver **libusb/WinUSB** cho thiết bị `1b8e:c003`, nếu không `pyusb` sẽ không thấy nó.

1. Tải **Zadig** (zadig.akeo.ie).
2. Cắm cáp OTG vào PC **khi box đang ở chế độ nạp** (xem mục 1).
3. Trong Zadig: `Options → List All Devices`, chọn **`1b8e c003`** (có thể hiện là *USB download gadget*), chọn driver **WinUSB**, bấm **Replace Driver** / **Install Driver**.

> Thư mục `winlib\libusb-1.0.dll` đi kèm đã đủ để `pyusb` dùng — nhưng **driver** vẫn phải cài bằng Zadig (một lần cho mỗi máy).

---

## 1. Vào chế độ nạp (`c003`)

```
1. Rút adapter 12V ra khỏi box.
2. Cắm cáp USB: đầu OTG của box  ->  cổng USB của PC.
```
Box xuất hiện dưới dạng `1b8e:c003` trong **1–2 giây đầu**, sau ~25 s nó chuyển sang fastboot (`18d1:0d02`) rồi biến mất khi Android lên. Vì vậy: **chạy script trước, rồi mới cắm cáp**.

> Nếu box đang chạy Android: rút cáp, rút điện, rồi cắm lại cáp USB là vào lại `c003`.

---

## 2. Unlock (10 giây)

```bat
python t550.py unlock
```

Script gửi đúng 1 lệnh:

```
setenv lock 10000000; setenv oemlock unlock; saveenv
```

rồi **đọc lại env từ flash** để in ra kết quả:

```
lock    = 10000000
oemlock = unlock
>>> UNLOCK THANH CONG.
```

Kiểm tra bằng fastboot (tuỳ chọn, cần driver fastboot cho `18d1:0d02`):

```
fastboot getvar unlocked     ->  OKAYyes
fastboot getvar secure       ->  OKAYno
fastboot erase misc          ->  OKAY          (truoc khi unlock: FAILlocked device)
fastboot flashing unlock     ->  FAILunlock_ability is 0, can not unlock   <- binh thuong
```

### Vì sao là `10000000` và vì sao cần `oemlock`

| Biến | Giá trị đúng | Lý do |
|---|---|---|
| `lock` | `10000000` | u-boot sinh chuỗi này bằng `sprintf(lock_d,"%d%d00%d%d%d0", …)`. Giá trị `10100000` (mặc định) có `lock[4]='1'` nên hàm `check_lock()` **luôn** trả về *locked*, dù đã "unlock". |
| `oemlock` | `unlock` | **Đây mới là cổng chặn thật.** Thiếu nó, `fastboot flashing unlock` báo `please unlock oem lock first !`. |

Đã unlock thì **giữ vĩnh viễn** (nằm trong phân vùng `env`, không mất khi up firmware).

> ⚠️ Đừng dùng `fastboot oem unlock` / `flashing unlock` một mình — trên box này nó không ăn, vì `unlock_ability` trong `misc` = 0.

---

## 3. Chuẩn bị USB boot Armbian

1. Tải image: **github.com/ophub/amlogic-s9xxx-armbian** → mục *Releases* → bản `Armbian_*_Aml-s9xxx_bookworm_*_s905x2_*.img`.
2. Ghi ra USB bằng **balenaEtcher** hoặc **Win32DiskImager**.
3. Mở phân vùng **FAT (511 MB)** của USB, sửa `uEnv.txt` — **đây là bước quan trọng nhất**, sai dtb là box không có mạng:

```ini
LINUX=/zImage
INITRD=/uInitrd
FDT=/dtb/amlogic/meson-g12a-x96-max-rmii.dtb
APPEND=root=UUID=... rootflags=data=writeback rw rootwait rootfstype=ext4 console=ttyAML0,115200n8 console=tty0 no_console_suspend consoleblank=0 fsck.fix=yes fsck.repair=yes net.ifnames=0 max_loop=128 cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory swapaccount=1 video=HDMI-A-1:1920x1080@60e plymouth.enable=0
```

| dtb | Kết quả trên T550 |
|---|---|
| `meson-g12a-x96-max.dtb` | Boot được nhưng **LAN không lên** (đèn tắt) — dtb này mô tả PHY gigabit ngoài |
| **`meson-g12a-x96-max-rmii.dtb`** | ✅ Đúng: `Meson G12A Internal PHY`, link `100Mbps/Full`, WiFi AP6398S chạy |

---

## 4. Boot Armbian từ USB

```bat
python t550.py boot usb
```

(đặt `bootcmd` để u-boot tự tìm `s905_autoscript` trên USB)

Rút cáp USB, cắm **adapter 12V**, chờ ~90 s → Armbian boot, màn hình HDMI hiện `armbian login:`.

**Đăng nhập lần đầu:** `root` / `1234` (mặc định của ophub).

> Nếu SSH vào mà sai mật khẩu: rút USB ra khỏi box, cắm vào PC và sửa `shadow` trực tiếp (xem mục 8) — đừng loay hoay đoán mật khẩu.

---

## 5. Cài lên eMMC (xoá luôn Android)

Trên box (qua SSH hoặc HDMI):

```bash
armbian-install
```

| Câu hỏi | Chọn |
|---|---|
| `Please Input ID` | **302** = `X96-Max-2GB,A95X-F2` → `meson-g12a-x96-max-rmii.dtb` |
| `file system type` | **1** (ext4) |
| còn lại | Enter mặc định |

Xong: `poweroff`, rút USB stick.

---

## 6. Cho box boot từ eMMC

`bootcmd` hiện vẫn trỏ về USB; rút stick là nó rơi về Android (đã bị xoá → treo). Sửa env một lần nữa:

```bat
python t550.py boot emmc
```

Đặt:
```
se      = fatload mmc 1 ${loadaddr} emmc_autoscript; autoscr ${loadaddr}
bootcmd = run se; run storeboot
```

> **u-boot đánh số:** eMMC = `mmc 1`, USB = `usb 0` (trên T550 — không phải `mmc 0` như nhiều tài liệu).

Rút cáp USB, **rút luôn USB stick**, cắm 12V → box boot thẳng từ eMMC.

```bat
python t550.py boot android    # muon quay ve Android goc (neu con)
```

---

## 7. Sau khi cài — 3 thứ nên làm

### a) Không có internet dù LAN thông
Nếu ping được gateway `192.168.1.1`, mở được web router, nhưng `ping 8.8.8.8` fail → **router chặn theo MAC**. Đổi MAC tĩnh:

```bash
nmcli con mod "Wired connection 1" 802-3-ethernet.cloned-mac-address 02:11:22:33:44:55
nmcli con mod (Tên Wifi bạn) wifi.cloned-mac-address 02:11:22:33:44:66
nmcli con up "Wired connection 1"; nmcli con up (Tên Wifi bạn)
```

### b) Đồng hồ sai → apt báo `Not live until ...`
```bash
date -u -s "(Thời gian thực của bạn)"; hwclock -w; timedatectl set-ntp true
timedatectl set-timezone Asia/Ho_Chi_Minh
```

### c) Vào box bằng tên, khỏi nhớ IP
```bash
hostnamectl set-hostname t550
apt install -y avahi-daemon libnss-mdns && systemctl enable --now avahi-daemon
ssh root@t550.local
```

---

## 8. Sửa mật khẩu / cài SSH key trực tiếp trên USB (khi không vào được)

Trên Windows dùng WSL (cần quyền admin):

```powershell
usbipd list                                    # tim busid cua "USB Mass Storage"
usbipd bind   --busid 1-13
usbipd attach --wsl --busid 1-13
```

```bash
# trong WSL
lsblk                                          # thuong la /dev/sdX2 (ext4)
mount /dev/sdX2 /mnt/t
openssl passwd -6 -salt abc 1234               # -> $6$abc$...
nano /mnt/t/etc/shadow                         # thay field thu 2 cua dong root:
                                               # root:$6$abc$...:18993:0:99999:7:::
mkdir -p /mnt/t/root/.ssh && chmod 700 /mnt/t/root/.ssh
cp authorized_keys /mnt/t/root/.ssh/ && chmod 600 /mnt/t/root/.ssh/authorized_keys
chown -R 0:0 /mnt/t/root
umount /mnt/t
```

Lưu ý: `sp_lstchg` (field 3) nên là số **nhỏ hơn** ngày hiện tại — nếu để ngày tương lai, PAM có thể coi như hết hạn.
(`wsl --mount` trên nhiều máy bị `ERROR_INVALID_DRIVE` → dùng `usbipd` như trên.)

---

## 9. Lỗi thường gặp

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| `Khong thay 1b8e:c003` | Chưa cài driver WinUSB (Zadig), hoặc cắm cáp khi đã quá 2 s. Rút cáp → chạy script → cắm lại. **Không cắm adapter 12V cùng lúc.** |
| Lệnh dài bị cắt cụt | `c003` cắt lệnh > ~120 ký tự. Nối bằng `;` nhưng giữ **mỗi lệnh < 110 ký tự** (script đã chia sẵn). |
| `setenv` + `saveenv` qua fastboot không lưu | Phải chạy qua **c003** — `saveenv` ở đây ghi thật vào phân vùng `env`. |
| `please unlock oem lock first !` | Thiếu `oemlock=unlock`. |
| `flashing unlock` → `unlock_ability is 0` | Bình thường = box **đã** unlock. |
| Ghi env báo `USBError [Errno 32] Pipe error` | Phải `epout.write()` **cả 64 KB trong 1 lần**, không chia chunk. |
| Boot Armbian nhưng LAN đèn tắt, không có IP | Sai dtb → dùng `meson-g12a-x96-max-rmii.dtb`. |
| SSH `Authentication failed` dù đã sửa shadow | **Kiểm tra host key / MAC**: rất dễ SSH nhầm sang thiết bị khác trong nhà cũng mở port 22 (TV Android, NAS, Pi…). So `ssh_host_ed25519_key.pub` trên USB với key server trả về, hoặc so MAC với MAC trong env u-boot. |
| Sửa file trên USB mà box không nhận | Box đang chạy từ **page cache** cũ. Rút **adapter 12V** 10 s rồi cắm lại — tắt bằng phần mềm không đủ. |

---

## 10. Tham khảo kỹ thuật

**Giao thức `c003`** (USB OTG, vendor-specific):

| Kênh | Cách gọi |
|---|---|
| Lệnh | `ctrl(0x40, 0x34, wValue=0, wIndex=2, "lenh\0")` → đọc `ep 0x81` (trả `success` / `failed`) |
| Ghi dữ liệu | `ctrl(0x40, 0x32, 1, 0xFFFF, pack('<IIIIHH', retry, len, seq, amls_sum(data), 0x00EF, 0x200))` rồi **1 lần** `epout.write(data)` |
| Đọc dữ liệu | `ctrl(0xC0, 0x33, size, blocks, pack('<IIII',0,size,0,0))` rồi `epin.read(size)` |

`amls_sum` = tổng 32-bit little-endian theo từng word 4 byte.

**Phân vùng `env`:**

```
partition-size:env  = 0x800000 (8 MB), partition-type = raw
nhung u-boot chi dung 64 KB:  ENV_SIZE = 0x10000
byte 0..3  = zlib.crc32(body[0..0xFFFC])
body       = chuoi "key=value\0" , ket thuc bang \0\0 , phan con lai = 0
```

Đọc/ghi env: `upload store env normal 0x10000` / `download store partition env normal 0x10000`.

**Biến env quan trọng:**

```
lock=10000000        oemlock=unlock        disableunlock=0
bootcmd=run se; run storeboot
se=fatload mmc 1 ${loadaddr} emmc_autoscript; autoscr ${loadaddr}
start_autoscript=usb start; fatload usb 0 ${loadaddr} s905_autoscript; autoscr ${loadaddr}
```

---

## Nguồn tham khảo
- Image & script: **ophub/amlogic-s9xxx-armbian**
- Họ SoC Amlogic G12A: mainline U-Boot / Linux meson-g12a

Chia sẻ tự do. Nếu box bạn brick: vẫn còn `c003` (cắm cáp USB là vào lại) — box này gần như không brick được chừng nào `u-boot` ở `boot0/boot1` còn nguyên.
