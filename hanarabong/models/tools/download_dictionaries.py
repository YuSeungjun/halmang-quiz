"""Fetch the two public dictionary files used by the learner translation project."""
import hashlib
import http.cookiejar
import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from hanarabong.paths import PROJECT_ROOT

DEST = PROJECT_ROOT / 'data'
PORTAL = 'https://www.data.go.kr'
CSV_PAGE = PORTAL + '/data/15134718/fileData.do'
PDF_PAGE = 'https://www.jje.go.kr/underedu/board/view.jje?boardId=BBS_0000493&dataSid=83933&menuCd=DOM_000001002004000000'


def csv_download(client):
    with client.open(CSV_PAGE, timeout=30):
        pass

    def post(path, fields):
        req = Request(PORTAL + path, data=urlencode(fields).encode(),
                      headers={'X-Requested-With': 'XMLHttpRequest', 'Referer': CSV_PAGE})
        with client.open(req, timeout=30) as response:
            return json.load(response)

    info = post('/tcs/dss/selectFileDataDownload.do', {
        'publicDataPk': '15134718', 'publicDataDetailPk': 'uddi:b794ad54-ae39-4497-bc26-d4b0c500d59d',
        'atchFileId': '', 'fileDetailSn': '1', 'publicDataTyCode': 'PR0051'})
    fields = {key: info[key] for key in ('atchFileId', 'fileDetailSn')}
    if post('/cmm/cmm/check-limit.json', fields).get('needCaptcha') is not False:
        raise RuntimeError('공공데이터포털에서 직접 CSV를 내려받으세요. ' + CSV_PAGE)
    fields['dataNm'] = info['dataSetFileDetailInfo']['dataNm']
    return Request(PORTAL + '/cmm/cmm/fileDownload.do?' + urlencode(fields), headers={'Referer': CSV_PAGE})


def fetch(client, target, request, digest):
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
        print(f'{target.name} · {target.stat().st_size:,} bytes')
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        with client.open(request(), timeout=60) as response, temp.open('wb') as out:
            while chunk := response.read(256 * 1024):
                out.write(chunk)
        if hashlib.sha256(temp.read_bytes()).hexdigest() != digest:
            raise ValueError(f'공식 파일의 버전을 확인하세요. {target.name}')
        os.replace(temp, target)
        print(f'{target.name} · {target.stat().st_size:,} bytes')
    finally:
        temp.unlink(missing_ok=True)


if __name__ == '__main__':
    DEST.mkdir(exist_ok=True)
    client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    client.addheaders = [('User-Agent', 'Mozilla/5.0')]
    fetch(client, DEST / 'nikl-regional-vocabulary.csv', lambda: csv_download(client),
          '87f9949e452c037072615ea25f2f4d45c01525fe2ef7fbedc4c7cfa4035bb906')
    fetch(client, DEST / 'jeju-dictionary-2009.pdf',
          lambda: PDF_PAGE.replace('/view.jje', '/download.jje') + '&command=update&fileSid=91602',
          '62594281406878144a0bfc94975c0b84ca185ee01f7daa42b93ec1cfe6402496')
