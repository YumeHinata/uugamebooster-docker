#!/usr/bin/env python3
"""验证 Xbox + NS 加速通道 — 流量检查"""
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

# 1. TUN 设备 — watchdog 是否覆盖了所有
sec("1. TUN 设备状态")
print(d("ip -br link show type tun 2>/dev/null"))
print("\n--- tun163 ---")
print(d("ip addr show tun163 2>/dev/null | grep -E 'inet |state'"))
print("\n--- tun164 ---")
out = d("ip addr show tun164 2>/dev/null | grep -E 'inet |state'")
print(out if out else "(not found)")
print("\n--- tun165 ---")
out = d("ip addr show tun165 2>/dev/null | grep -E 'inet |state'")
print(out if out else "(not found)")

# 2. 策略路由
sec("2. 加速设备策略路由")
print(d("ip rule show | grep -E 'from 192.168|fwmark 0x16'"))

# 3. 路由表大小
sec("3. 路由表统计")
for t in ['163', '164', '165', '179', '180', '181']:
    n = d(f"ip route show table {t} 2>/dev/null | wc -l")
    if n and n != '0':
        print(f"table {t}: {n} routes")

# 4. iptables mangle — 哪些设备被 MARK
sec("4. iptables mangle 设备规则")
print(d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null | grep -E '192.168|Chain|pkts'"))
print("\n--- nat PREROUTING (DNAT 命中) ---")
print(d("iptables -t nat -L PREROUTING -n -v 2>/dev/null | grep -E '192.168|163.163|pkts'"))

# 5. conntrack — 找加速标记的连接
sec("5. 加速连接 (mark != 0)")
# 先找哪些 IP 有加速标记
for ip in ['192.168.0.212', '192.168.0.247']:
    ct = d(f"conntrack -L -s {ip} 2>/dev/null | grep -E 'mark=3[5-6][0-9]' | head -5")
    if ct:
        print(f"\n{ip} (有加速标记):")
        print(ct)
    else:
        print(f"\n{ip}: 0 个加速连接")

# 找 NS 的 IP
print("\n--- 活跃设备 IP ---")
print(d("cat /proc/net/arp 2>/dev/null | grep -v '00:00:00:00'"))

# 6. MITM frames 中 acced:true 统计
sec("6. 加速成功统计 (acced:true)")
for line in d("grep 'acced.*true' /tmp/mitm_frames.log 2>/dev/null | tail -10").split('\n'):
    if 'acc_stat' in line:
        try:
            b64 = line.split('"acc_stat"')[1].split('"')[2] if '"acc_stat"' in line else ''
            if b64:
                data = json.loads(base64.b64decode(b64))
                print(f"  {data.get('domain',{}).get('hostname','?')}: type={data.get('domain',{}).get('type','?')} acced={data.get('domain',{}).get('acced','?')} send={data.get('domain',{}).get('send',0)} recv={data.get('domain',{}).get('recv',0)}")
        except:
            pass

# 7. 代理隧道连接
sec("7. 代理隧道 (qemu 到外部)")
tunnels = d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '192.168' | wc -l")
print(f"活跃隧道数: {tunnels}")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '192.168' | head -10"))

# 8. 检查加速设备数量
sec("8. 当前加速设备")
# 看 ip rule 中多少设备专用路由
dev_count = d("ip rule show | grep -c 'from 192.168'")
print(f"加速设备数: {dev_count}")
print(d("ip rule show | grep 'from 192.168'"))

# 9. 最新的 MITM frames (看实时通信)
sec("9. MITM frames 最新 5 条")
print(d("tail -5 /tmp/mitm_frames.log 2>/dev/null | head -200"))

ssh.close()
print("\nDone.")
