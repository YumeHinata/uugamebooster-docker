#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""系统性根因调查: nft/QEMU/内核兼容性"""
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
# 1. 宿主机版本信息 — nft/iptables/kernel
# ============================================================
print("=" * 70)
print("【1. 宿主机环境】")
print("=" * 70)

for cmd in [
    'uname -r',
    'nft --version 2>&1',
    'which nft; file $(which nft) 2>/dev/null',
    'ldd $(which nft) 2>/dev/null',
    'iptables --version 2>&1; which iptables',
    'xtables-nft-multi --version 2>&1; which xtables-nft-multi 2>/dev/null; which xtables-legacy-multi 2>/dev/null',
    'ls -la /usr/lib/x86_64-linux-gnu/xtables/ 2>/dev/null; ls -la /usr/lib/xtables/ 2>/dev/null',
    'ls -la /lib/xtables/ 2>/dev/null',
    'opkg list-installed 2>/dev/null | grep -E "nft|iptables|kmod-nf|xtables"',
    'lsmod 2>/dev/null | grep -E "nf_|xt_|nft"',
    'cat /proc/version 2>/dev/null',
    'sysctl net.netfilter.nf_conntrack_acct 2>/dev/null',
    'sysctl net.bridge.bridge-nf-call-iptables 2>/dev/null',
]:
    out, err = run(cmd)
    if out.strip():
        print(f"  [{cmd[:60]}]: {out.strip()[:200]}")
    if err.strip():
        print(f"  [{cmd[:60]}] ERR: {err.strip()[:200]}")

# ============================================================
# 2. 容器内版本信息
# ============================================================
print("\n" + "=" * 70)
print("【2. 容器内环境 (nx30pro-qemu)】")
print("=" * 70)

for cmd in [
    'nft --version 2>&1',
    'which nft; ls -la $(which nft) 2>/dev/null',
    'qemu-aarch64 --version 2>&1',
    'which qemu-aarch64; ls -la $(which qemu-aarch64) 2>/dev/null',
    'iptables --version 2>&1; which iptables',
    'ls -la /usr/sbin/xtables-nft-multi* /usr/sbin/iptables* 2>/dev/null',
    'dpkg -l | grep -E "nftables|iptables|qemu" 2>/dev/null',
    'cat /etc/debian_version 2>/dev/null',
]:
    out, err = run(f"docker exec nx30pro-qemu sh -c '{cmd}'")
    if out.strip():
        print(f"  [{cmd[:60]}]: {out.strip()[:200]}")
    if err.strip():
        print(f"  [{cmd[:60]}] ERR: {err.strip()[:200]}")

# ============================================================
# 3. 测试宿主机 nft/iptables 在容器内可用性
# ============================================================
print("\n" + "=" * 70)
print("【3. 宿主机原生 nft 在容器内交叉测试】")
print("=" * 70)

# 测试 nsenter 方式
out, _ = run("docker exec nx30pro-qemu sh -c 'nsenter --net=/proc/1/ns/net nft list tables 2>&1'")
print(f"  nsenter nft: {out[:300]}")

# 测试直接挂载宿主机 nft 二进制 (看ldd依赖)
out, _ = run("docker exec nx30pro-qemu sh -c 'ls -la /host/usr/sbin/nft 2>/dev/null; ldd /host/usr/sbin/nft 2>&1'")
print(f"  宿主机 nft ldd: {out[:300]}")

# 测试 chroot 宿主机 nft
out, _ = run("docker exec nx30pro-qemu sh -c 'chroot /host /usr/sbin/nft list tables 2>&1' 2>/dev/null || echo 'chroot_not_available'")
print(f"  chroot /host nft: {out[:300]}")

# 测试宿主机 xtables-nft-multi
out, _ = run("docker exec nx30pro-qemu sh -c 'chroot /host /usr/sbin/xtables-nft-multi iptables -L -n 2>&1 | head -10' 2>/dev/null || echo 'chroot_not_available'")
print(f"  chroot xtables-nft-multi: {out[:300]}")

# ============================================================
# 4. QEMU 版本与已知bug检查
# ============================================================
print("\n" + "=" * 70)
print("【4. QEMU 版本与 ioctl 翻译能力】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c 'qemu-aarch64 --version 2>&1'")
print(f"QEMU版本: {out[:200]}")

# Check if QEMU supports TUNSETIFF properly
out, _ = run("docker exec nx30pro-qemu sh -c 'qemu-aarch64 -h 2>&1 | grep -i \"tun\\|ioctl\" | head -5'")
print(f"QEMU help TUN: {out[:200]}")

# Check what kernel version QEMU emulates
out, _ = run("docker exec nx30pro-qemu sh -c 'qemu-aarch64 -version 2>&1'")
print(f"QEMU version full: {out[:200]}")

# ============================================================
# 5. strace uuplugin t2p 相关 syscall
# ============================================================
print("\n" + "=" * 70)
print("【5. uuplugin t2p_handle 失败 syscall 分析】")
print("=" * 70)

# Check if strace is available
out, _ = run("docker exec nx30pro-qemu sh -c 'which strace 2>/dev/null'")
if out.strip():
    # Get uuplugin PID
    out, _ = run("docker exec nx30pro-qemu sh -c 'ps aux | grep \"qemu-aarch64.*uuplugin\" | grep -v grep | awk \"{print \\$2}\"'")
    pid = out.strip()
    if pid:
        # Attach strace for 5 seconds, filter for interesting syscalls
        out, _ = run(f"docker exec nx30pro-qemu sh -c 'timeout 8 strace -f -p {pid} -e trace=network,socket,ioctl 2>&1 | tail -40'", timeout=15)
        print(f"strace (PID={pid}) network/socket/ioctl:")
        print(out[:1500])
else:
    print("strace 不可用")

# ============================================================
# 6. 容器内直接测试 nft 到底为什么会 SIGSEGV
# ============================================================
print("\n" + "=" * 70)
print("【6. nft SIGSEGV 精确原因】")
print("=" * 70)

# Test individual nft operations
for cmd in [
    'nft list tables 2>&1',
    'nft list ruleset 2>&1 | head -5',
    'nft add table ip TEST_TABLE 2>&1; nft list table ip TEST_TABLE 2>&1; nft delete table ip TEST_TABLE 2>&1',
    'nft --debug=netlink list tables 2>&1 | head -20',
]:
    out, _ = run(f"docker exec nx30pro-qemu sh -c '{cmd}'")
    result = out[:500]
    if 'Segmentation fault' in result or 'SIGSEGV' in result:
        print(f"  [{cmd[:50]}] >>> SIGSEGV!")
        print(f"    {result}")
    elif 'Error' in result:
        print(f"  [{cmd[:50]}] Error: {result[:200]}")
    else:
        print(f"  [{cmd[:50]}] OK: {result[:150]}")

# ============================================================
# 7. 检查宿主机是否有 /host 挂载
# ============================================================
print("\n" + "=" * 70)
print("【7. 宿主机根文件系统挂载检查】")
print("=" * 70)

out, _ = run("docker inspect nx30pro-qemu --format '{{json .Mounts}}' 2>&1")
print(f"容器挂载: {out[:500]}")

# ============================================================
# 8. t2p_handle 完整错误信息提取
# ============================================================
print("\n" + "=" * 70)
print("【8. t2p_handle FATAL 完整字段】")
print("=" * 70)

out, _ = run("docker exec nx30pro-qemu sh -c \"grep 't2p_handle.cpp' /tmp/mitm_monitor.log 2>/dev/null | tail -3\"")
if out:
    # Extract the complete log fields
    for line in out.split('\n')[:3]:
        print(f"  {line[:500]}")

# Check if there are any protocol-level errors
out, _ = run("docker exec nx30pro-qemu sh -c \"grep -E 't2p|tun2proxy|tun2sysock' /tmp/mitm_monitor.log 2>/dev/null | grep -v 't2p_handle.cpp:21' | tail -10\"")
if out:
    print(f"\n  t2p/tun2proxy 非FATAL消息:")
    for l in out.split('\n')[:10]:
        print(f"  {l[:300]}")

ssh.close()
print("\n" + "=" * 70)
print("【调查完成】")
print("=" * 70)
