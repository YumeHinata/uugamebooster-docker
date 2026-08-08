#!/usr/bin/env python
"""Deploy uugamebooster Docker image to router via paramiko."""
import paramiko, sys, os

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'
tar_path = r'd:\code03\uugamebooster-docker\uugamebooster.tar'
remote_path = '/tmp/uugamebooster.tar'

print(f'Connecting to {host}...')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)
print('SSH connected.')

# Check status
stdin, stdout, stderr = ssh.exec_command('df -h /tmp | tail -1; echo "---"; docker ps -a 2>/dev/null | head -5')
print(stdout.read().decode().strip())

# SCP
print(f'Uploading {os.path.getsize(tar_path)/1024/1024:.1f}MB...')
sftp = ssh.open_sftp()
sftp.put(tar_path, remote_path, confirm=True)
sftp.close()
print('Upload complete.')

# Load and run
cmds = [
    'docker load -i /tmp/uugamebooster.tar 2>&1',
    'docker stop nx30pro-qemu 2>/dev/null; docker rm nx30pro-qemu 2>/dev/null; true',
    'docker run -d --name nx30pro-qemu --network host --cap-add NET_ADMIN --cap-add NET_RAW --cap-add SYS_PTRACE --cap-add SYS_ADMIN -v /dev/net/tun:/dev/net/tun --restart unless-stopped uugamebooster-docker-qemu:latest 2>&1',
    'sleep 3; docker ps | grep nx30pro',
]
for cmd in cmds:
    print(f'>> {cmd[:80]}...')
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=120)
    out = stdout.read().decode()
    err = stderr.read().decode()
    if out.strip(): print(out.strip())
    if err.strip(): print(f'ERR: {err.strip()[:500]}')

ssh.close()
print('\nDeployment complete.')
