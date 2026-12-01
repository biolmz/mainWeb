#!/usr/bin/env python3
"""扫描腾讯云 COS 存储桶，生成资料下载中心的 files.json。

用法（在仓库任意目录执行均可）:
    COS_SECRET_ID=... COS_SECRET_KEY=... python scripts/gen_list.py

输出固定写入仓库根目录的 files.json，由 GitHub Actions
(.github/workflows/update-files.yml) 每 6 小时自动更新。
"""
import json
import os
from pathlib import Path
from urllib.parse import quote

from qcloud_cos import CosConfig, CosS3Client

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "files.json"
TMP_PATH = ROOT / "files.json.tmp"

BUCKETS = [
    {"bucket": "lmz-1375687844", "region": "ap-nanjing"},
    {"bucket": "danaz-beijing-1375687844", "region": "ap-beijing"},
]

TYPE_MAP = {
    'pdf':  ('doc', 'pdf', 'PDF'),
    'docx': ('doc', 'docx', 'DOCX'),
    'doc':  ('doc', 'docx', 'DOC'),
    'xlsx': ('doc', 'xlsx', 'XLSX'),
    'xls':  ('doc', 'xlsx', 'XLS'),
    'pptx': ('doc', 'pptx', 'PPTX'),
    'ppt':  ('doc', 'pptx', 'PPT'),
    'zip':  ('archive', 'zip', 'ZIP'),
    'rar':  ('archive', 'zip', 'RAR'),
    '7z':   ('archive', 'zip', '7Z'),
    'mp4':  ('video', 'video', 'MP4'),
    'mov':  ('video', 'video', 'MOV'),
    'avi':  ('video', 'video', 'AVI'),
    'mp3':  ('audio', 'audio', 'MP3'),
    'wav':  ('audio', 'audio', 'WAV'),
    'flac': ('audio', 'audio', 'FLAC'),
    'png':  ('image', 'image', 'PNG'),
    'jpg':  ('image', 'image', 'JPG'),
    'jpeg': ('image', 'image', 'JPEG'),
    'gif':  ('image', 'image', 'GIF'),
    'webp': ('image', 'image', 'WEBP'),
}


def human_size(bytes_val):
    bytes_val = int(bytes_val)
    if bytes_val >= 1024**3:
        return f"{bytes_val / 1024**3:.1f} GB"
    elif bytes_val >= 1024**2:
        return f"{bytes_val / 1024**2:.1f} MB"
    elif bytes_val >= 1024:
        return f"{bytes_val / 1024:.0f} KB"
    else:
        return f"{bytes_val} B"


def scan_bucket(bucket_name, region, secret_id, secret_key):
    config = CosConfig(Region=region, SecretId=secret_id, SecretKey=secret_key)
    client = CosS3Client(config)

    all_files = []
    marker = ""
    while True:
        response = client.list_objects(Bucket=bucket_name, Marker=marker, MaxKeys=1000)
        contents = response.get("Contents", [])
        for obj in contents:
            key = obj["Key"]
            if key.endswith('/'):
                continue
            size = int(obj["Size"])
            if size == 0:
                continue

            ext = key.split('.')[-1].lower() if '.' in key else ''
            cat, icon, ext_upper = TYPE_MAP.get(ext, ('doc', 'file', ext.upper() or 'FILE'))

            all_files.append({
                "name": key,
                "size": human_size(size),
                "date": obj.get("LastModified", "")[:10],
                "cat": cat,
                "icon": icon,
                "ext": ext_upper,
                "url": f"https://{bucket_name}.cos.{region}.myqcloud.com/{quote(key, safe='/')}"
            })

        if response.get("IsTruncated") == "true":
            marker = response.get("NextMarker", "")
        else:
            break

    return all_files


def main():
    secret_id = os.environ.get('COS_SECRET_ID')
    secret_key = os.environ.get('COS_SECRET_KEY')
    if not secret_id or not secret_key:
        raise SystemExit("缺少环境变量 COS_SECRET_ID / COS_SECRET_KEY")

    all_files = []
    for cfg in BUCKETS:
        print(f"Scanning {cfg['bucket']}...")
        try:
            files = scan_bucket(cfg['bucket'], cfg['region'], secret_id, secret_key)
            all_files.extend(files)
            print(f"  Found {len(files)} files")
        except Exception as e:
            print(f"  Error: {e}")

    # 按日期倒序
    all_files.sort(key=lambda x: x['date'], reverse=True)

    # 写入临时文件，和现有 files.json 对比，无变化则跳过
    content = json.dumps(all_files, ensure_ascii=False, indent=2)
    if OUT_PATH.exists() and OUT_PATH.read_text(encoding='utf-8') == content:
        print("No changes detected, skipping commit")
        return

    TMP_PATH.write_text(content, encoding='utf-8')
    os.replace(TMP_PATH, OUT_PATH)
    print(f"Updated {len(all_files)} files -> {OUT_PATH.name}")


if __name__ == "__main__":
    main()
