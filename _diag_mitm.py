#!/usr/bin/env python3
"""MITM 代理是否崩溃 + uuplugin 连接状态"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

print("=== MITM monitor 进程 ===")
print(d("ps aux 2>/dev/null | grep -E 'mitm|python' | grep -v grep"))

print("\n=== uuplugin 进程 ===")
print(d("ps aux 2>/dev/null | grep -E 'uuplugin|qemu' | grep -v grep"))

print("\n=== TCP 连接到 UU 服务器 ===")
print(d("ss -tnp 2>/dev/null | head -30"))

print("\n=== frames 文件大小 + 最后修改时间 ===")
print(d("ls -la /tmp/mitm_frames.log /tmp/mitm_monitor.log 2>/dev/null"))

print("\n=== 容器内直达 UU 服务器 IP 测试 ===")
print(d("timeout 3 nc -zv 106.2.95.34 16000 2>&1 || echo '(nc failed)'"))

print("\n=== DNS 解析 UU 注册服 ===")
print(d("nslookup rglg.uu.163.com 2>/dev/null || echo '(dns fail)'"))

# 关键: 检查 MITM 代理端口是否还在 listen
print("\n=== MITM 代理端口 (本地转发) ===")
print(d("ss -tlnp 2>/dev/null | grep -E '16000|mitm|proxy'"))

ssh.close()
