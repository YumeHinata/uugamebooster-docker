#!/usr/bin/env python3
"""验证泛化 TUN watchdog"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

time.sleep(5)  # 等 uuplugin 启动

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

print("=== TUN devices ===")
print(d("ip -br link show type tun 2>/dev/null"))

print("\n=== tun163 IP ===")
print(d("ip addr show tun163 2>/dev/null | grep 'inet ' || echo '(not configured yet)'"))

print("\n=== tun164 IP ===")
print(d("ip addr show tun164 2>/dev/null | grep 'inet ' || echo '(not configured yet)'"))

print("\n=== table 163 ===")
r163 = d("ip route show table 163 2>/dev/null | wc -l")
print(f"routes: {r163}")

print("\n=== table 164 ===")
r164 = d("ip route show table 164 2>/dev/null | wc -l")
print(f"routes: {r164}")

print("\n=== container logs (watchdog) ===")
stdin, stdout, stderr = ssh.exec_command("docker logs nx30pro-qemu 2>&1 | tail -3", timeout=15)
print(stdout.read().decode(errors='replace').strip())

ssh.close()
