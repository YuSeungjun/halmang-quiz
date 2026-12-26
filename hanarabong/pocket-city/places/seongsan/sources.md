# 성산일출봉

- 정상 전망대 상세 구역의 중심은 북위 33.45948°, 동경 126.93986°이며 한 변은 200m다. 일출봉 전경은 이 지점에서 동쪽으로 162m, 남쪽으로 125m 떨어진 곳을 중심으로 가로세로 1,080m를 담는다. 두 모형 모두 북쪽 정렬이다. [OpenStreetMap 기여자](https://www.openstreetmap.org/copyright)의 지도 선형을 사용했다. 원본 좌표와 추출 범위는 osm.json에 있다.
- [제주관광공사 장소 소개 및 현장 사진](https://www.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500349)과 [Esri World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9) 항공사진에서 식생, 바위의 색, 길과 지형 배치를 확인했다. 사진을 화면에 복제하지 않았다.
- [Mapzen 지도 고도 자료와 출처](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)의 [N33E126 Skadi 타일](https://s3.amazonaws.com/elevation-tiles-prod/skadi/N33/N33E126.hgt.gz)을 보간했다. 두 모형은 같은 높이 기준을 쓰며 해수면은 모형 좌표로 −83m다. 해돋이 배경의 분화구 능선도 같은 고도 자료에서 전망대 동쪽을 바라보는 방향으로 그렸다. 정상 전망대 위치는 [OSM](https://www.openstreetmap.org/node/3753656449)에서 가져왔다.
- 전경의 해안선과 바위 지대는 OSM의 coastline, bare_rock 도형에서 가져왔다. 항공사진으로 분화구 가장자리의 범위를 잡고 고도 격자에서 능선을 추적했다. 30m 간격 자료로 표현하기 어려운 절벽의 급경사와 바위 봉우리, 응회암의 층리, 파도는 사진을 참고해 그렸다. 전망대 좌석과 해돋이 시각도 삽화다.
- 전경을 다시 만들 때는 Shapely 2.1 이상 환경에서 `python hanarabong/pocket-city/places/seongsan/prepare_overview.py N33E126.hgt.gz`를 실행한 뒤 `python hanarabong/pocket-city/build.py --place seongsan`으로 미니어처를 조립한다.
