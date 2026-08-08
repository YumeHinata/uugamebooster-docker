#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""深度分析: TUN163消失原因 + 网络状态 + 通道流量"""
import sys, io, paramiko, time, re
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
# 1. 完整网络接口状态
# ============================================================
print("=" * 70)
print("【1. 容器内所有网络接口】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'ip link show 2>&1'")
print(out)

print("\n--- 接口地址 ---")
out, _ = run("docker exec nx30pro-qemu sh -c 'ip addr show 2>&1'")
print(out)

# ============================================================
# 2. TUN163 存活检查 + 创建时间
# ============================================================
print("\n" + "=" * 70)
print("【2. TUN163 详细状态】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'ip -d link show tun163 2>&1; echo \"---\"; ip link show dev tun163 2>&1'")
print(out)

# Check if TUN163 device node exists
out, _ = run("docker exec nx30pro-qemu sh -c 'ls -la /dev/net/tun 2>&1; ls -la /dev/tun* 2>&1'")
print(f"\n/dev/tun: {out}")

# ============================================================
# 3. 进程打开的文件描述符 (看谁持有 TUN)
# ============================================================
print("\n" + "=" * 70)
print("【3. 谁持有 TUN fd？】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'ls -la /proc/*/fd/ 2>/dev/null | grep -E \"tun|163|164\" || echo \"no tun fd found\"'")
print(out)

# Check uuplugin's fds
out, _ = run("docker exec nx30pro-qemu sh -c 'ls -la /proc/126/fd/ 2>/dev/null'")
if out:
    print(f"\nuuplugin (PID 126) fds:")
    # Count and categorize
    lines = out.strip().split('\n')
    tun_fds = [l for l in lines if 'tun' in l.lower()]
    socket_fds = [l for l in lines if 'socket' in l.lower()]
    print(f"  总 fd 数: {len(lines)}")
    print(f"  TUN fd 数: {len(tun_fds)}")
    print(f"  Socket fd 数: {len(socket_fds)}")
    for l in tun_fds:
        print(f"  {l.strip()}")

# ============================================================
# 4. 策略路由表
# ============================================================
print("\n" + "=" * 70)
print("【4. 策略路由 + 路由表 163】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'ip rule show 2>&1'")
print(out)

out, _ = run("docker exec nx30pro-qemu sh -c 'ip route show table 163 2>&1'")
print(f"\n路由表 163:")
print(out)

out, _ = run("docker exec nx30pro-qemu sh -c 'ip route show table 179 2>&1'")
print(f"\n路由表 179:")
print(out)

# ============================================================
# 5. iptables/nft DNAT 规则检查
# ============================================================
print("\n" + "=" * 70)
print("【5. NAT/DNAT 加速规则】")
print("=" * 70)

# Check nft nat table for virtual IP DNAT
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list table ip XU_ACC_MAIN_nat 2>&1 | head -40'")
print(out)

out, _ = run("docker exec nx30pro-qemu sh -c 'nft list table ip XU_ACC_DEVICE_nat 2>&1 | head -40'")
if out:
    print(f"\n--- DEVICE NAT ---")
    print(out[:500])

# ============================================================
# 6. 检查 conntrack 中加速IP与TUN的关系
# ============================================================
print("\n" + "=" * 70)
print("【6. conntrack 加速流量分析】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'conntrack -L 2>&1 | grep -E \"10\\.210\\.88\\.|192\\.168\\.0\\.\" | head -30'")
if out:
    for line in out.split('\n')[:20]:
        # Parse src/dst
        src_match = re.search(r'src=([\d.]+)', line)
        dst_match = re.search(r'dst=([\d.]+)', line)
        sport_match = re.search(r'sport=(\d+)', line)
        dport_match = re.search(r'dport=(\d+)', line)
        proto_match = re.search(r'(tcp|udp)\s+\d+', line)
        pkt_match = re.search(r'packets=(\d+)', line)
        byte_match = re.search(r'bytes=(\d+)', line)
        
        if src_match:
            src = src_match.group(1)
            dst = dst_match.group(1) if dst_match else "?"
            sport_val = sport_match.group(1) if sport_match else "?"
            dport_val = dport_match.group(1) if dport_match else "?"
            pkts = pkt_match.group(1) if pkt_match else "?"
            bytes_val = byte_match.group(1) if byte_match else "?"
            proto = proto_match.group(1) if proto_match else "?"
            
            # Flag: 192.168.0.x → 10.210.88.x means DNAT is working
            is_nat = '192.168' in src and '10.210' in dst
            is_reply = '10.210' in src and '192.168' in dst
            
            tag = ""
            if is_nat: tag = "[DNAT 客户端->加速IP]"
            elif is_reply: tag = "[反向 加速IP->客户端]"
            
            print(f"  {proto:4s} {src}:{sport_val:>5s} -> {dst}:{dport_val:>5s}  pkts={pkts:>3s} bytes={bytes_val:>5s} {tag}")

# ============================================================
# 7. 容器重启历史
# ============================================================
print("\n" + "=" * 70)
print("【7. 容器重启历史】")
print("=" * 70)
out, _ = run("docker inspect nx30pro-qemu --format '{{.State.StartedAt}}' 2>&1")
print(f"容器启动时间: {out}")

out, _ = run("docker inspect nx30pro-qemu --format '{{.State.FinishedAt}}' 2>&1")
print(f"上次停止时间: {out}")

# Check if container restarted
out, _ = run("docker inspect nx30pro-qemu --format '{{.RestartCount}}' 2>&1")
print(f"重启次数: {out}")

# ============================================================
# 8. uuplugin 上报的 server 连接状态
# ============================================================
print("\n" + "=" * 70)
print("【8. MITM 中 uuplugin 上报到 server 的加速状态】")
print("=" * 70)
out, _ = run("docker exec nx30pro-qemu sh -c 'grep -E \"accel_node|server_node|accel_status|start_acc|stop_acc|proxy_port|t2p\" /tmp/mitm_monitor.log 2>/dev/null | tail -20'")
if out:
    print(out)
else:
    print("(无相关日志)")

# Check for ANY tun-related messages in MITM
out, _ = run("docker exec nx30pro-qemu sh -c 'grep -i \"tun\" /tmp/mitm_monitor.log 2>/dev/null | tail -20'")
if out:
    print(f"\n--- TUN 相关消息 ---")
    print(out)

# ============================================================
# 9. 检查网络命名空间
# ============================================================
print("\n" + "=" * 70)
print("【9. 网络命名空间 + 宿主机 TUN】")
print("=" * 70)
out, _ = run("ip link show tun163 2>&1")
print(f"宿主机 tun163: {out}")

out, _ = run("ip link show tun164 2>&1")
print(f"宿主机 tun164: {out}")

# Check if TUN device is in host namespace
out, _ = run("ls -la /dev/net/tun 2>&1")
print(f"宿主机 /dev/net/tun: {out}")

ssh.close()
print("\n" + "=" * 70)
print("【深度分析完成】")
print("=" * 70)
