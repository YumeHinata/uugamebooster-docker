#!/usr/bin/env python3
"""诊断: 插件未联网 — MITM连接状态 + uuplugin 状态"""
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

# 1. 容器状态
sec("1. 容器运行状态")
stdin, stdout, stderr = ssh.exec_command("docker ps --format '{{.Status}}' --filter name=nx30pro-qemu", timeout=15)
print("Container:", stdout.read().decode().strip())

# 2. uuplugin + guardian 进程
sec("2. 核心进程")
print(d("ps aux 2>/dev/null | grep -E 'uuplugin|guardian|qemu' | grep -v grep"))

# 3. MITM 连接状态 — 最近 30 行
sec("3. MITM frames 最近 30 行")
frames = d("tail -30 /tmp/mitm_frames.log 2>/dev/null")
if frames:
    for line in frames.split('\n'):
        if len(line) > 200:
            print(line[:200] + "...")
        else:
            print(line)
else:
    print("(empty — MITM 可能未运行)")

# 4. MITM 监控日志 (断连线索)
sec("4. MITM monitor 日志")
mon = d("tail -20 /tmp/mitm_monitor.log 2>/dev/null")
print(mon if mon else "(empty)")

# 5. 容器完整日志 (看崩溃/重启)
sec("5. 容器日志 (最近 15 行)")
stdin, stdout, stderr = ssh.exec_command("docker logs --tail 15 nx30pro-qemu 2>&1", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# 6. uuplugin stderr
sec("6. uuplugin stderr (最近 10 行)")
print(d("tail -10 /tmp/uuplugin_stderr.log 2>/dev/null"))

# 7. 检查 UU 服务器连接
sec("7. uuplugin 到 UU 服务器的 TCP 连接")
print(d("ss -tnp 2>/dev/null | grep -E 'qemu|uuplugin' | grep -v '127.0.0.1' | head -20"))

# 8. 检查最近是否有 SIGKILL
sec("8. uuplugin 进程是否刚重启")
print(d("dmesg | grep -i -E 'killed|oom|segfault' | tail -5 || echo '(none)'"))

ssh.close()
print("\nDone.")
