#!/usr/bin/env python3
"""重启 MITM 代理"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

# 检查 MITM 参数
cmd = "cat /tmp/mitm_monitor.log 2>/dev/null | head -3"
stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=15)
print("last log:", stdout.read().decode(errors='replace').strip())

# 启动 MITM (后台)
cmd = "nohup python3 /tmp/uu_mitm_monitor.py > /tmp/mitm_monitor.log 2>&1 & echo 'MITM_PID='$!"
stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=15)
print("start:", stdout.read().decode(errors='replace').strip())

import time; time.sleep(2)

# 验证
cmd = "ps aux 2>/dev/null | grep -E 'mitm|python' | grep -v grep"
stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=15)
print("process:", stdout.read().decode(errors='replace').strip())

# 检查 16000 端口
cmd = "ss -tlnp 2>/dev/null | grep 16000"
stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=15)
print("port 16000:", stdout.read().decode(errors='replace').strip())

ssh.close()
