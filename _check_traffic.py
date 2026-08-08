#!/usr/bin/env python3
"""验证 Xbox + NS 加速流量"""
import paramiko, json, base64

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*60}")
    print(f"  {t}")
    print(f"{'='*60}")

# 1. TUN
sec("1. TUN 设备")
print(d("ip -br link show type tun 2>/dev/null"))
print("\nIP:")
for t in ['tun163','tun164','tun165','utun']:
    out = d(f"ip addr show {t} 2>/dev/null | grep -E 'inet |state' | head -2")
    if out: print(f"  {t}: {out}")

# 2. 策略路由
sec("2. 策略路由 (设备级)")
print(d("ip rule show | grep -E 'from 192.168|fwmark 0x16'"))

# 3. 路由表
sec("3. 路由表")
for t in ['163','164','165','179','180','181']:
    n = d(f"ip route show table {t} 2>/dev/null | wc -l")
    if n and n != '0':
        print(f"  table {t}: {n} routes")

# 4. iptables — 关键!
sec("4. iptables mangle (MARK 规则)")
print(d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null | head -30"))
print("\n--- nat (DNAT 劫持) ---")
print(d("iptables-legacy -t nat -L PREROUTING -n -v 2>/dev/null | head -20"))

# 5. 加速标记连接
sec("5. conntrack 加速标记")
# 找活跃加速设备
arp = d("cat /proc/net/arp 2>/dev/null")
print("[ARP]")
for line in arp.split('\n'):
    if '192.168' in line and '00:00:00:00' not in line:
        print(f"  {line}")

# 查 Xbox (212) + NS 的 IP
print("\n[conntrack 加速标记 mark >= 0x160]")
for ip in ['192.168.0.212']:
    ct = d(f"conntrack -L -s {ip} 2>/dev/null | grep 'mark=' | head -10")
    if ct:
        for line in ct.split('\n'):
            m = line.strip()
            if 'mark=' in m:
                print(f"  {m}")
    else:
        print(f"  {ip}: 0 connections")

# 查所有设备的加速 mark
print("\n[所有 mark >= 352 (0x160)]")
all_ct = d("conntrack -L 2>/dev/null | grep -E 'mark=3[5-9][0-9]|mark=[4-9][0-9][0-9]' | head -15")
if all_ct:
    for line in all_ct.split('\n'):
        print(f"  {line.strip()}")
else:
    print("  None")

# 6. 代理隧道流量
sec("6. 代理隧道")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '192.168' | awk '{print $5,$6}' | sort | uniq -c | sort -rn | head -15"))

# 7. MITM acced 统计
sec("7. acced:true 统计")
stats = d("grep 'acced.*true' /tmp/mitm_frames.log 2>/dev/null | tail -5")
if stats:
    for line in stats.split('\n'):
        print(line[:250])
else:
    print("  None")

# 8. 最近 frames
sec("8. 最近 MITM 帧 (最近 3)")
print(d("tail -3 /tmp/mitm_frames.log 2>/dev/null"))

ssh.close()
print("\nDone.")
