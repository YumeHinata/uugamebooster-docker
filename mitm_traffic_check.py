#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""MITM断连重注册分析 + 通道双向流量连通性检测"""
import sys, io, paramiko, time, json, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from collections import defaultdict, Counter
from datetime import datetime

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)

def _time_diff(t1, t2):
    try:
        h1, m1, s1 = map(int, t1.split(':'))
        h2, m2, s2 = map(int, t2.split(':'))
        d1 = h1 * 3600 + m1 * 60 + s1
        d2 = h2 * 3600 + m2 * 60 + s2
        if d2 < d1:
            d2 += 86400
        return f"{d2 - d1}s"
    except:
        return "?"

def run(cmd, timeout=20):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# ============================================================
# 1. 获取 MITM 完整日志，分析断连/重连事件
# ============================================================
print("=" * 70)
print("【1. MITM 断连/重连事件分析】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'wc -l /tmp/mitm_monitor.log 2>/dev/null; cat /tmp/mitm_monitor.log 2>/dev/null'")
lines = out.split('\n')
total_lines = len(lines) - 1  # exclude wc line
print(f"MITM 日志总行数: {total_lines}")

# 解析关键事件
disconn_events = []    # TCP断开 / Socket close
reconn_events = []     # TLS重握手 / 新连接建立
tls_events = []        # TLS握手
error_events = []      # 错误
tun_events = []        # TUN相关
heartbeat_events = []  # 心跳/keepalive

for i, line in enumerate(lines):
    ts_match = re.search(r'(\d{2}:\d{2}:\d{2})', line)
    ts = ts_match.group(1) if ts_match else "??:??:??"
    
    # TCP close / disconnect
    if re.search(r'close|disconnect|RST|FIN|broken pipe|reset by peer|connection refused|EOF', line, re.I):
        disconn_events.append((ts, i+2, line[:200]))
    # TLS re-handshake / new connection
    elif re.search(r'Client Hello|Server Hello|handshake|TLS.*reuse|session.*new|connect to', line, re.I):
        reconn_events.append((ts, i+2, line[:200]))
    # TLS events
    elif re.search(r'TLS|ssl|certificate|cipher|tls_version', line, re.I):
        tls_events.append((ts, i+2, line[:200]))
    # Errors
    elif re.search(r'error|fail|timeout|refused|unreachable', line, re.I):
        error_events.append((ts, i+2, line[:200]))
    # TUN
    elif re.search(r'tun|TUN|tun163|tun164', line):
        tun_events.append((ts, i+2, line[:200]))
    # Heartbeat
    elif re.search(r'heartbeat|keepalive|ping|pong|alive', line, re.I):
        heartbeat_events.append((ts, i+2, line[:200]))

print(f"\n[MITM 事件统计]")
print(f"  TCP断开/关闭:  {len(disconn_events)}")
print(f"  TLS重连/握手:  {len(reconn_events)}")
print(f"  TLS事件:       {len(tls_events)}")
print(f"  错误事件:      {len(error_events)}")
print(f"  TUN事件:       {len(tun_events)}")
print(f"  心跳保活:      {len(heartbeat_events)}")

if disconn_events:
    print(f"\n[TCP断开事件] (最近20条):")
    for ts, ln, text in disconn_events[-20:]:
        print(f"  [{ts}] L{ln}: {text}")

if reconn_events:
    print(f"\n[TLS重连/新握手事件] (最近20条):")
    for ts, ln, text in reconn_events[-20:]:
        print(f"  [{ts}] L{ln}: {text}")

if error_events:
    print(f"\n[错误事件] (最近20条):")
    for ts, ln, text in error_events[-20:]:
        print(f"  [{ts}] L{ln}: {text}")

# 分析断连→重连时间差
if disconn_events and reconn_events:
    print(f"\n[断连->重连时间关联分析]:")
    # 找到时间紧密的事件对
    for d_ts, d_ln, d_text in disconn_events[-10:]:
        d_time = d_ts
        nearby_reconn = [r for r in reconn_events if r[0] >= d_time]
        if nearby_reconn:
            r_ts, r_ln, r_text = nearby_reconn[0]
            print(f"  断连 [{d_ts}] → 重连 [{r_ts}]  (间隔约 {_time_diff(d_ts, r_ts)})")
            print(f"    断: {d_text[:120]}")
            print(f"    连: {r_text[:120]}")

# ============================================================
# 2. 获取 natflushd FIFO 日志
# ============================================================
print("\n" + "=" * 70)
print("【2. natflushd FIFO 行为日志】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'cat /tmp/natflushd.log 2>/dev/null | tail -80'")
if out:
    print(out)
else:
    # Try other locations
    out, _ = run("docker exec nx30pro-qemu sh -c 'find /tmp -name \"*natflush*\" -o -name \"*fifo*\" 2>/dev/null; cat /tmp/natflush*.log 2>/dev/null | tail -50'")
    if out:
        print(out)
    else:
        print("[WARN] 未找到 natflushd 日志")

# ============================================================
# 3. 同期容器日志 (docker logs)
# ============================================================
print("\n" + "=" * 70)
print("【3. 容器启动以来事件时间线】")
print("=" * 70)
out, _ = run("docker logs nx30pro-qemu 2>&1 | tail -60")
print(out)

# ============================================================
# 4. uuplugin stderr 日志
# ============================================================
print("\n" + "=" * 70)
print("【4. uuplugin stderr 错误日志】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'cat /tmp/uuplugin_stderr.log 2>/dev/null | tail -40'")
if out:
    print(out)
else:
    print("(无内容)")

# ============================================================
# 5. TUN163/TUN164 流量统计 (RX/TX 包数对比)
# ============================================================
print("\n" + "=" * 70)
print("【5. TUN 通道双向流量连通性检测】")
print("=" * 70)

for tun in ['tun163', 'tun164']:
    out, _ = run(f"docker exec nx30pro-qemu sh -c 'ip -s link show {tun} 2>&1'")
    if "Device" in out and "not found" not in out:
        print(f"\n--- {tun} ---")
        # Parse RX/TX stats
        rx_bytes = re.search(r'RX:.*?bytes\s+(\d+)', out)
        tx_bytes = re.search(r'TX:.*?bytes\s+(\d+)', out)
        rx_pkts  = re.search(r'RX:.*?packets\s+(\d+)', out)
        tx_pkts  = re.search(r'TX:.*?packets\s+(\d+)', out)
        rx_errors = re.search(r'RX:.*?errors\s+(\d+)', out)
        tx_errors = re.search(r'TX:.*?errors\s+(\d+)', out)
        rx_dropped = re.search(r'RX:.*?dropped\s+(\d+)', out)
        tx_dropped = re.search(r'TX:.*?dropped\s+(\d+)', out)
        
        rxb = int(rx_bytes.group(1)) if rx_bytes else 0
        txb = int(tx_bytes.group(1)) if tx_bytes else 0
        rxp = int(rx_pkts.group(1)) if rx_pkts else 0
        txp = int(tx_pkts.group(1)) if tx_pkts else 0
        rxe = int(rx_errors.group(1)) if rx_errors else 0
        txe = int(tx_errors.group(1)) if tx_errors else 0
        rxd = int(rx_dropped.group(1)) if rx_dropped else 0
        txd = int(tx_dropped.group(1)) if tx_dropped else 0
        
        print(f"  RX: {rxp} pkts / {rxb} bytes | errors={rxe} dropped={rxd}")
        print(f"  TX: {txp} pkts / {txb} bytes | errors={txe} dropped={txd}")
        
        if rxp > 0 and txp > 0:
            ratio = min(rxp, txp) / max(rxp, txp) * 100
            print(f"  [OK] 双向流量活跃 (RX/TX比: {ratio:.0f}%)")
        elif rxp > 0 and txp == 0:
            print(f"  [WARN] 仅 RX 有流量，TX 为零 -- 上行不通！")
        elif rxp == 0 and txp > 0:
            print(f"  [WARN] 仅 TX 有流量，RX 为零 -- 下行不通！")
        else:
            print(f"  [FAIL] 零流量！TUN 通道未实际使用")
        print(out)
    else:
        print(f"\n--- {tun}: 不存在 ---")

# ============================================================
# 6. TUN 抓包 10 秒 (检查是否有实际游戏流量)
# ============================================================
print("\n" + "=" * 70)
print("【6. TUN163/TUN164 实时抓包 (10秒)】")
print("=" * 70)

# Start tcpdump in background, capture 10s
for tun in ['tun163', 'tun164']:
    out, _ = run(f"docker exec nx30pro-qemu sh -c 'timeout 8 tcpdump -i {tun} -nn -c 20 2>&1 || true'", timeout=15)
    if out and "listening" in out.lower():
        lines_out = out.strip().split('\n')
        pkt_lines = [l for l in lines_out if 'IP ' in l or 'packets captured' in l]
        print(f"\n--- {tun} 抓包 ---")
        for l in pkt_lines[-20:]:
            print(f"  {l}")
        # Check if any actual data packets
        data_pkts = [l for l in lines_out if 'IP ' in l and 'length' in l]
        if data_pkts:
            print(f"  [OK] 抓到 {len(data_pkts)} 个数据包")
        else:
            print(f"  [WARN] 无数据包")
    elif out:
        print(f"\n--- {tun} ---")
        print(out[:500])
    else:
        print(f"\n--- {tun}: (无输出) ---")

# ============================================================
# 7. conntrack 加速连接检查
# ============================================================
print("\n" + "=" * 70)
print("【7. conntrack 加速通道连接】")
print("=" * 70)

# Check for connections with mark (fwmark) that indicate accelerated traffic
out, _ = run("docker exec nx30pro-qemu sh -c 'conntrack -L 2>&1 | head -60'")
if out:
    # Filter for marked connections or game ports
    marked = [l for l in out.split('\n') if 'mark=' in l.lower()]
    game_ports = [l for l in out.split('\n') if re.search(r'dport=(8[0-9]{3}|9[0-9]{3}|1[0-9]{4}|2[0-9]{3}|3[0-9]{3}|4[0-9]{3}|5[0-9]{3})', l)]
    
    if marked:
        print(f"[OK] 有 MARK 的连接: {len(marked)} 条")
        for m in marked[:10]:
            print(f"  {m[:150]}")
    else:
        print("[WARN] 无 MARK 连接 -- 加速流量可能未进入 conntrack")
    
    if game_ports:
        print(f"\n[GAME] 疑似游戏端口连接: {len(game_ports)} 条")
        for g in game_ports[:10]:
            print(f"  {g[:150]}")
    else:
        print("[WARN] 未发现疑似游戏端口连接")
    
    print(f"\n总 conntrack 连接数: {len(out.split(chr(10)))}")
else:
    print("[WARN] conntrack 命令无输出 (可能需要 nf_conntrack_netlink)")

# ============================================================
# 8. iptables 规则计数 (看是否有命中)
# ============================================================
print("\n" + "=" * 70)
print("【8. iptables/nft 规则命中计数】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'nft list ruleset 2>&1 | grep -E \"counter packets [1-9]|counter packets 0\" | head -30'")
if out:
    print("非零命中规则:")
    nonzero = [l for l in out.split('\n') if 'packets 0' not in l]
    for l in nonzero[:20]:
        print(f"  {l.strip()}")
    
    zero_count = len([l for l in out.split('\n') if 'packets 0' in l])
    print(f"\n零命中规则数: {zero_count}")

# ============================================================
# 9. 进程状态 & FIFO 管道
# ============================================================
print("\n" + "=" * 70)
print("【9. 进程 & FIFO 状态】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'ps aux 2>&1 | grep -E \"uuplugin|qemu|guardian|natflush|mitm|tcpdump\" | grep -v grep'")
print("进程列表:")
print(out)

out, _ = run("docker exec nx30pro-qemu sh -c 'ls -la /tmp/*.fifo /tmp/*.pipe /tmp/uu* 2>/dev/null; ls -la /var/run/uu* 2>/dev/null'")
if out:
    print(f"\nFIFO/管道文件:")
    print(out)

# ============================================================
# 10. uuplugin 自身日志
# ============================================================
print("\n" + "=" * 70)
print("【10. uuplugin 日志 (accel_node/connect)】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'cat /tmp/uuplugin_stderr.log 2>/dev/null'")
if out:
    # Search for connection-related
    for keyword in ['accel', 'node', 'connect', 'proxy', 'tun', 'server', 'FATAL', 'error']:
        matches = [l for l in out.split('\n') if keyword.lower() in l.lower()]
        if matches:
            print(f"\n[{keyword}] ({len(matches)} 条):")
            for m in matches[-5:]:
                print(f"  {m[:200]}")

ssh.close()
print("\n" + "=" * 70)
print("【分析完成】")
print("=" * 70)
