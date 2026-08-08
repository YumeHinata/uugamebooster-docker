#!/usr/bin/env python3
"""硬证明：TUN 流量计数器 + 实时抓包"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

print("=" * 50)
print("  硬证据：TUN 接口流量 + 中继连接")
print("=" * 50)

# 1. TUN 计数器 —— 证明数据流过 TUN
print("\n[1] TUN 接口 RX/TX 字节数")
for t in ['tun163','tun164','utun']:
    out = d(f"ip -s link show {t} 2>/dev/null | grep -E '^[0-9]|RX:|TX:'")
    if out: print(f"\n{t}:\n{out}")

# 2. 等 5 秒再对比
print("\n[2] 等待 5 秒后对比计数器...")
before = {}
for t in ['tun163','tun164']:
    before[t] = {}
    rx = d(f"ip -s link show {t} 2>/dev/null | grep 'RX:' -A1 | tail -1 | awk '{{print $1}}'")
    tx = d(f"ip -s link show {t} 2>/dev/null | grep 'TX:' -A1 | tail -1 | awk '{{print $1}}'")
    before[t]['rx'] = int(rx) if rx else 0
    before[t]['tx'] = int(tx) if tx else 0

time.sleep(5)

for t in ['tun163','tun164']:
    rx = d(f"ip -s link show {t} 2>/dev/null | grep 'RX:' -A1 | tail -1 | awk '{{print $1}}'")
    tx = d(f"ip -s link show {t} 2>/dev/null | grep 'TX:' -A1 | tail -1 | awk '{{print $1}}'")
    rx_now = int(rx) if rx else 0
    tx_now = int(tx) if tx else 0
    drx = rx_now - before[t]['rx']
    dtx = tx_now - before[t]['tx']
    print(f"  {t}: +{drx} bytes RX, +{dtx} bytes TX in 5s {'[OK]' if (drx+dtx)>0 else '[IDLE]'}")

# 3. 实时抓包 3 秒 — 证明有真实流量
print("\n[3] tcpdump 3秒实时抓包 (tun163 和 tun164):")
cap = d("timeout 3 tcpdump -i any -n -c 10 '(host 172.19.163.1 or host 172.19.164.1)' 2>/dev/null | head -10", timeout=10)
if cap:
    print(cap)
else:
    print("  (无实时匹配包 — 可能 UDP 不在 any 接口可见)")

# 4. 中继隧道活跃连接 —— 流量去向
print("\n[4] 到中继服务器的活跃 TCP 连接:")
relays = d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -E ':6987|:6280|:10018|:8040|:8033|:10114' | awk '{printf \"%-30s %s\\n\", $6, $1}' | sort -u")
print(relays if relays else "(none)")

# 5. 直接证明：iptables MARK 计数器是增量的
print("\n[5] iptables MARK 实时命中 (PKTS):")
print(d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null | grep -E '212.*MARK|247.*MARK|220.*MARK' | awk '{print $1,$2,$8,$12,$13}'"))

# 6. 最关键：看 fwmark 对应的路由表 default 是否经过 tun
print("\n[6] fwmark 路由最终去向:")
print("  0x163 →", d("ip route show table 163 2>/dev/null"))
print("  0x164 →", d("ip route show table 164 2>/dev/null"))

# 7. PC Steam 特殊检查：385 个 MARKed 包去了哪里
print("\n[7] PC Steam MARK 385 pkts — 路由路径:")
# 模拟：从 247 出发，mark 0x163，看走哪条路由
print(d("ip route get 1.1.1.1 from 192.168.0.247 mark 0x163 2>/dev/null"))
print(d("ip route get 1.1.1.1 from 192.168.0.247 2>/dev/null"))

ssh.close()
print("\nDone.")
