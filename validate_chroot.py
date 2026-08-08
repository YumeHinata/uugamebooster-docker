#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""验证 chroot 宿主机 nft/iptables 方案可行性"""
import sys, io, paramiko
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
# Step 1: 在不重启容器的情况下挂载 host / 到 /host
# ============================================================
print("=" * 70)
print("【Step 1: 挂载宿主机根目录到容器 /host】")
print("=" * 70)

# Check if already mounted
out, _ = run("docker exec nx30pro-qemu sh -c 'ls /host/usr/sbin/nft 2>/dev/null && echo ALREADY_MOUNTED || echo NOT_MOUNTED'")
print(f"当前挂载状态: {out}")

if 'NOT_MOUNTED' in out:
    # We can't mount without restarting, but let's test with nsenter approach
    print("需要重启容器才能挂载，先用其他方式验证...")
    
    # Alternative: use nsenter to access host namespace
    out, _ = run("docker exec nx30pro-qemu sh -c 'nsenter --mount=/proc/1/ns/mnt --net=/proc/1/ns/net /usr/sbin/nft list tables 2>&1'")
    print(f"nsenter host nft: {out[:300]}")
    
    out, _ = run("docker exec nx30pro-qemu sh -c 'nsenter --mount=/proc/1/ns/mnt --net=/proc/1/ns/net /usr/sbin/xtables-nft-multi iptables -L INPUT -n 2>&1 | head -10'")
    print(f"nsenter host iptables: {out[:300]}")
else:
    # Already mounted, test directly
    print("")

# ============================================================
# Step 2: 检查宿主机 nft/iptables 二进制依赖
# ============================================================
print("\n" + "=" * 70)
print("【Step 2: 宿主机 nft 二进制依赖分析】")
print("=" * 70)

out, _ = run("ldd /usr/sbin/nft 2>&1")
print(f"nft 动态链接:")
for line in out.split('\n'):
    print(f"  {line.strip()}")

out, _ = run("ldd /usr/sbin/xtables-nft-multi 2>&1")
print(f"\nxtables-nft-multi 动态链接:")
for line in out.split('\n'):
    print(f"  {line.strip()}")

# Check if musl libc is available
out, _ = run("ls -la /lib/libc.so /lib/ld-musl-x86_64.so.1 /usr/lib/libnftables.so.1 /usr/lib/libmnl.so.0 /usr/lib/libnftnl.so.11 2>&1")
print(f"\n关键 musl 库: {out[:400]}")

# ============================================================
# Step 3: 直接在宿主机测试 nft（通过 SSH）证明宿主机 nft 工作正常
# ============================================================
print("\n" + "=" * 70)
print("【Step 3: 宿主机 nft 直接测试】")
print("=" * 70)

out, _ = run("nft list tables 2>&1")
print(f"宿主机 nft list tables: {out[:300]}")

# ============================================================
# Step 4: 用 nsenter 完整测试（模拟挂载后的行为）
# ============================================================
print("\n" + "=" * 70)
print("【Step 4: nsenter 完整功能测试】")
print("=" * 70)

# Test all nft operations via nsenter 
for cmd in [
    "nft list tables 2>&1",
    "nft add table ip PROBE_TABLE 2>&1; nft list table ip PROBE_TABLE 2>&1; nft delete table ip PROBE_TABLE 2>&1",
    "nft list ruleset 2>&1 | head -20",
]:
    out, _ = run(f"docker exec nx30pro-qemu sh -c 'nsenter --mount=/proc/1/ns/mnt --net=/proc/1/ns/net /usr/sbin/{cmd}'")
    result = out[:400]
    if 'Segmentation fault' in result:
        print(f"  [{cmd[:50]}] SIGSEGV!")
    else:
        print(f"  [{cmd[:50]}] OK")
        # Print first few lines
        for l in result.split('\n')[:5]:
            print(f"    {l}")

# Test xtables-nft-multi
print("\n  --- xtables-nft-multi ---")
out, _ = run("docker exec nx30pro-qemu sh -c 'nsenter --mount=/proc/1/ns/mnt --net=/proc/1/ns/net /usr/sbin/xtables-nft-multi iptables -L INPUT -n 2>&1 | head -10'")
print(f"  xtables-nft-multi iptables:")
for l in out.split('\n')[:10]:
    print(f"    {l}")

# ============================================================
# Step 5: 确认方案可行后，检查需要暴露哪些宿主机路径
# ============================================================
print("\n" + "=" * 70)
print("【Step 5: 宿主机需要的文件清单（供 Dockerfile 挂载）】")
print("=" * 70)

for f in [
    '/usr/sbin/nft',
    '/usr/sbin/xtables-nft-multi',
    '/usr/sbin/xtables-legacy-multi',
    '/lib/libc.so',
    '/lib/ld-musl-x86_64.so.1',
    '/usr/lib/libnftables.so.1',
    '/usr/lib/libmnl.so.0',
    '/usr/lib/libnftnl.so.11',
    '/usr/lib/libgcc_s.so.1',
    '/lib/libgcc_s.so.1',
    '/usr/lib/xtables/',
    '/lib/xtables/',
]:
    out, _ = run(f"ls -la {f} 2>&1")
    exists = "存在" if "No such" not in out else "不存在"
    print(f"  {f}: {exists}")

ssh.close()
print("\n" + "=" * 70)
print("【验证完成】")
print("=" * 70)
