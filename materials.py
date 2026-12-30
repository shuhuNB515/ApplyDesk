"""Local, in-memory resume import. No paths or URLs are accepted as sources."""
import base64
import io
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

MAX_FILE = 5 * 1024**2


def _pdf(raw):
    if not raw.startswith(b'%PDF-'):
        raise ValueError
    result = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-', '-'], input=raw,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=12, check=True)
    return result.stdout.decode().replace('\f', '\n')



def _docx(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        part = archive.getinfo('word/document.xml')
        if part.file_size > 8 * 1024**2:
            raise ValueError
        xml = archive.read(part)
    if b'<!DOCTYPE' in xml.replace(b'\0', b''):
        raise ValueError
    chunks = []
    for _, element in ET.iterparse(io.BytesIO(xml), events=('end',)):
        tag = element.tag.split('}')[-1]
        if tag == 't':
            chunks.append(element.text or '')
        elif tag in ('p', 'br', 'cr'):
            chunks.append('\n')
        elif tag == 'tab':
            chunks.append('\t')
        element.clear()
    return ''.join(chunks)



def _txt(raw):
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    try:
        return raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return raw.decode('gb18030')


def run(d):
    name, data = d.get('name'), d.get('data')
    if not isinstance(name, str) or not isinstance(data, str):
        return {'error': '请选择本地文件'}
    parser = {'.txt': _txt, '.docx': _docx, '.pdf': _pdf}.get(Path(name).suffix.lower())
    if not parser:
        return {'error': '仅支持 TXT、PDF 和 DOCX'}
    if len(data) > 4 * ((MAX_FILE + 2) // 3):
        return {'error': '文件不能超过 5 MB'}
    try:
        raw = base64.b64decode(data, validate=True)
        if len(raw) > MAX_FILE:
            return {'error': '文件不能超过 5 MB'}
        text = parser(raw).replace('\r\n', '\n').replace('\r', '\n').strip()
    except FileNotFoundError:
        return {'error': 'PDF 解析需要本机安装 Poppler（pdftotext）'}
    except Exception:
        return {'error': '无法解析，请检查文件格式、编码或加密状态'}
    if not text or '\x00' in text:
        return {'error': '没有可用正文，扫描件请先在本机转为文字'}
    if len(text) > 200_000:
        return {'error': '简历正文不能超过 20 万字'}
    return {'text': text}
