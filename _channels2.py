#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精简通道检查 - 只抓关键指标，避免编码问题"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*65}")
    print(f"  {t}")
    print(f"{'='*65}")

# 1. TUN163 full info
sec("1. TUN163 status")
print(d("ip -d -s link show tun163"))
print()
print("addr:", d("ip addr show tun163 | grep inet"))

# 2. table 179 count + linkdown
sec("2. table 179 acceleration routes")
total = d("ip route show table 179 2>/dev/null | wc -l")
ld = d("ip route show table 179 2>/dev/null | grep -c linkdown || echo 0")
print(f"Total routes: {total}")
print(f"Linkdown: {ld}")
print("Sample:", d("ip route show table 179 2>/dev/null | head -3"))

# 3. XU_ACC nft tables
sec("3. XU_ACC nft tables")
for t in ["XU_ACC_MAIN_nat", "XU_ACC_MAIN_mangle", "XU_ACC_MAIN"]:
    c = d(f"nft list table ip {t} 2>/dev/null | wc -l")
    print(f"  {t}: {c} lines")

# 4. iptables nat PREROUTING (DNAT = acceleration)
sec("4. iptables nat PREROUTING (DNAT acceleration rules)")
print(d("iptables -t nat -L PREROUTING -n 2>/dev/null"))

# 5. iptables mangle PREROUTING (MARK rules)
sec("5. iptables mangle PREROUTING (fwmark)")
print(d("iptables -t mangle -L PREROUTING -n 2>/dev/null"))

# 6. ip rule
sec("6. ip rule show")
print(d("ip rule show"))

# 7. Proxy tunnel connections
sec("7. Active proxy tunnels")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '16000' | wc -l"), "proxy tunnels")
print()
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '16000' | head -15"))

# 8. H3C connection
sec("8. H3C server connection")
print(d("ss -tnp 2>/dev/null | grep '16000'"))

# 9. MITM tail
sec("9. MITM monitor tail")
print(d("tail -15 /tmp/mitm_monitor.log"))

# 10. compile / acc search
sec("10. compile and acc_switch in MITM")
out1 = d("grep -i 'compile' /tmp/mitm_frames.log 2>/dev/null | tail -5")
out2 = d("grep -i 'acc_switch' /tmp/mitm_frames.log 2>/dev/null | tail -5")
print(f"compile: {out1 if out1 else '(none)'}")
print(f"acc_switch: {out2 if out2 else '(none)'}")

# 11. natflushd
sec("11. natflushd tail")
print(d("tail -5 /tmp/natflushd.log"))

# 12. FD check - who owns tun163
sec("12. FD check - tun163 owner")
print(d("ls -l /proc/[0-9]*/fd 2>/dev/null | grep tun | head -10"))

ssh.close()
print("\n\nDone.")
