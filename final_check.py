#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""聚焦: conntrack流量方向 + nft空表原因 + tun163抓包"""
import sys, io, paramiko, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# ============================================================
# 1. TUN163 当前流量统计
# ============================================================
print("=" * 70)
print("【TUN163/TUN164/utun 流量统计】")
print("=" * 70)
for iface in ['tun163', 'tun164', 'utun']:
    out, _ = run(f"docker exec nx30pro-qemu sh -c 'ip -s link show {iface} 2>&1'")
    if out and 'not found' not in out:
        lines = out.split('\n')
        for l in lines:
            l = l.strip()
            if any(k in l for k in ['RX:', 'TX:', 'bytes', 'packets', 'errors', 'dropped']):
                print(f"  {l}")
        print()

# ============================================================
# 2. conntrack 流量方向分析
# ============================================================
print("=" * 70)
print("【conntrack 加速连接方向分析】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'conntrack -L 2>&1 | grep \"10\\.210\\.88\\.\" | head -30'")
if out:
    nat_count = 0    # 192→10.210 (上行DNAT)
    reply_count = 0  # 10.210→192 (下行)
    other_count = 0
    for line in out.split('\n'):
        if 'src=192.168' in line and 'dst=10.210' in line:
            nat_count += 1
            # Parse
            m = re.search(r'src=([\d.]+).*?sport=(\d+).*?dst=([\d.]+).*?dport=(\d+).*?packets=(\d+).*?bytes=(\d+)', line)
            if m:
                print(f"  [上行DNAT] {m.group(1)}:{m.group(2)} -> {m.group(3)}:{m.group(4)}  pkts={m.group(5)} bytes={m.group(6)}")
        elif 'src=10.210' in line and 'dst=192.168' in line:
            reply_count += 1
            m = re.search(r'src=([\d.]+).*?sport=(\d+).*?dst=([\d.]+).*?dport=(\d+).*?packets=(\d+).*?bytes=(\d+)', line)
            if m:
                print(f"  [下行] {m.group(1)}:{m.group(2)} -> {m.group(3)}:{m.group(4)}  pkts={m.group(5)} bytes={m.group(6)}")
        elif 'src=10.210' in line:
            other_count += 1
            m = re.search(r'src=([\d.]+).*?sport=(\d+).*?dst=([\d.]+).*?dport=(\d+).*?packets=(\d+).*?bytes=(\d+)', line)
            if m:
                print(f"  [加速IP出站] {m.group(1)}:{m.group(2)} -> {m.group(3)}:{m.group(4)}  pkts={m.group(5)} bytes={m.group(6)}")
    print(f"\n  上行(DNAT): {nat_count}  下行: {reply_count}  加速IP出站: {other_count}")

# ============================================================
# 3. 所有 nft 表列表 + 内容摘要
# ============================================================
print("\n" + "=" * 70)
print("【nftables 全部表及规则摘要】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
print(f"表列表: {out}")

# Check all XU_ACC tables
for table in out.split('\n'):
    table = table.strip()
    if not table: continue
    tname = table.replace('table ip ', '').replace('table inet ', '')
    content, _ = run(f"docker exec nx30pro-qemu sh -c 'nft list table ip {tname} 2>&1 | head -20'")
    rule_count = len([l for l in content.split('\n') if 'counter' in l or 'accept' in l or 'drop' in l or 'dnat' in l or 'snat' in l or 'mark' in l])
    empty = 'EMPTY' if ('counter' not in content and 'accept' not in content and 'drop' not in content and 'dnat' not in content) else f'{rule_count} rules'
    print(f"\n  {tname}: [{empty}]")
    # Show first few non-empty lines
    for l in content.split('\n')[:8]:
        l = l.strip()
        if l and l != '{':
            print(f"    {l}")

# ============================================================
# 4. iptables NAT (wrapper) - legacy mode check
# ============================================================
print("\n" + "=" * 70)
print("【iptables NAT 表 (wrapper → nft后端)】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'iptables -w -t nat -L -n 2>&1'")
print(out[:1000])

# ============================================================
# 5. TUN163 实时抓包 (10秒)
# ============================================================
print("\n" + "=" * 70)
print("【TUN163 实时抓包 15秒】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'timeout 12 tcpdump -i tun163 -nn -c 30 2>&1 || echo \"TIMEOUT_OR_DONE\"'", timeout=20)
# Extract packet lines
pkt_lines = [l.strip() for l in out.split('\n') if 'IP ' in l and 'length' in l]
if pkt_lines:
    print(f"抓到 {len(pkt_lines)} 个数据包:")
    for l in pkt_lines[:20]:
        print(f"  {l}")
else:
    print("无数据包 (可能是同步等待，或确实无流量)")
    # Show raw output
    for l in out.split('\n')[:5]:
        print(f"  {l}")

# ============================================================
# 6. utun also
# ============================================================
print("\n" + "=" * 70)
print("【utun 实时抓包 5秒】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'timeout 6 tcpdump -i utun -nn -c 10 2>&1 || echo \"TIMEOUT_OR_DONE\"'", timeout=12)
pkt_lines = [l.strip() for l in out.split('\n') if 'IP ' in l and 'length' in l]
if pkt_lines:
    print(f"抓到 {len(pkt_lines)} 个数据包:")
    for l in pkt_lines[:10]:
        print(f"  {l}")
else:
    print("无数据包")
    for l in out.split('\n')[:3]:
        print(f"  {l}")

# ============================================================
# 7. 宿主机 conntrack (看加速流量是否到host)
# ============================================================
print("\n" + "=" * 70)
print("【宿主机 conntrack 加速连接 (MARK)】")
print("=" * 70)
out, _ = run("conntrack -L 2>&1 | grep 'mark=' | head -15")
if out:
    for l in out.split('\n')[:10]:
        print(f"  {l[:200]}")
else:
    print("(无MARK连接)")

# ============================================================
# 8. MITM 日志中的 "Network is down" 时间点分析
# ============================================================
print("\n" + "=" * 70)
print("【Network is down 事件前后上下文】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'grep -n -B5 -A5 \"Network is down\\|tun2proxy report disconnected\" /tmp/mitm_monitor.log 2>/dev/null | head -80'")
if out:
    print(out)

# ============================================================
# 9. 检查是否有两个uuplugin实例
# ============================================================
print("\n" + "=" * 70)
print("【uuplugin 进程检查】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu ps aux 2>&1 | grep uuplugin")
print(out)

out, _ = run("docker exec nx30pro-qemu sh -c 'cat /var/run/uuplugin.pid 2>/dev/null; echo \"---\"; ps aux | grep qemu | grep -v grep'")
print(out)

ssh.close()
print("\n" + "=" * 70)
print("【分析完成】")
