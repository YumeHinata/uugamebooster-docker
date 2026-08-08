#!/usr/bin/env python3
"""上传镜像 + 部署容器"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def run(cmd, timeout=60):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors='replace').strip()
    err = stderr.read().decode(errors='replace').strip()
    return out, err

# 1. 上传 tar
print("[1] 上传 qemu_new.tar...")
sftp = ssh.open_sftp()
sftp.put('d:/code03/uugamebooster-docker/qemu_new.tar', '/tmp/qemu_new.tar')
sftp.close()
print("   [OK] done")

# 2. docker load
print("[2] docker load...")
out, err = run("docker load -i /tmp/qemu_new.tar", timeout=30)
print("   ", out)

# 3. docker compose down
print("[3] docker compose down...")
out, err = run("cd /root/uugamebooster && docker compose down 2>&1", timeout=30)
print("   ", out)

# 4. docker compose up -d
print("[4] docker compose up -d...")
out, err = run("cd /root/uugamebooster && docker compose up -d 2>&1", timeout=30)
print("   ", out)

# 5. 等 uuplugin 启动
import time; time.sleep(8)

# 6. verify MITM watchdog
print("[5] 验证 MITM + TUN...")
stdin, stdout, stderr = ssh.exec_command("docker logs --tail 20 nx30pro-qemu 2>&1 | grep -E 'MITM|uuplugin|watchdog|tun' | head -10", timeout=15)
print("   ", stdout.read().decode(errors='replace').strip())

# 7. check MITM port
stdin, stdout, stderr = ssh.exec_command("docker exec nx30pro-qemu ss -tlnp 2>/dev/null | grep 16000", timeout=15)
mitm = stdout.read().decode(errors='replace').strip()
print(f"\n[6] MITM 16000: {'[OK] LISTEN' if mitm else '[ERR] NOT LISTEN'}")

ssh.close()
print("\nDone. 请重新点击加速。")
