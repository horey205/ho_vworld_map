from flask import Flask, request, jsonify
from flask_cors import CORS
import requests

app = Flask(__name__)
# VWorld 프론트엔드(localhost:8000 등)에서 보낸 요청의 CORS 에러를 파이썬 수준에서 허용해 줍니다.
CORS(app)

# [새로 추가] 위경도를 직방이 사용하는 특수 구역 코드(Geohash) 최적의 5자리로 변환해 주는 로직!
def coords_to_geohash(lat, lng, precision=5):
    base32 = '0123456789bcdefghjkmnpqrstuvwxyz'
    lat_interval, lon_interval = [-90.0, 90.0], [-180.0, 180.0]
    geohash = []
    bits = [16, 8, 4, 2, 1]
    bit = 0
    ch = 0
    even = True
    while len(geohash) < precision:
        if even:
            mid = (lon_interval[0] + lon_interval[1]) / 2
            if lng > mid:
                ch |= bits[bit]
                lon_interval = [mid, lon_interval[1]]
            else:
                lon_interval = [lon_interval[0], mid]
        else:
            mid = (lat_interval[0] + lat_interval[1]) / 2
            if lat > mid:
                ch |= bits[bit]
                lat_interval = [mid, lat_interval[1]]
            else:
                lat_interval = [lat_interval[0], mid]
        even = not even
        if bit < 4:
            bit += 1
        else:
            geohash.append(base32[ch])
            bit = 0
            ch = 0
    return ''.join(geohash)

@app.route('/api/zigbang', methods=['GET'])
def get_zigbang_data():
    """
    [2단계 수업 목표] 
    직방 API를 우회 호출하여 프론트엔드로 전달하는 중계기.
    자바스크립트가 보내준 지도의 위도(lat), 경도(lng)를 분석하여 해당 지역 데이터를 뽑아옵니다.
    """
    lat = request.args.get('lat')
    lng = request.args.get('lng')
    
    # 🎯 좌표값이 넘어왔다면 파이썬 백엔드에서 지오해시를 즉석 계산해줍니다! (어려운 연산을 서버가 대신 처리)
    if lat and lng:
        geohash = coords_to_geohash(float(lat), float(lng), 5)
    else:
        # 혹시 좌표가 안 넘어왔다면 안전장치로 판교/분당 지역 기본값 적용
        geohash = request.args.get('geohash', 'wydkv')

    min_area = request.args.get('minPynArea', '10평이하')
    max_area = request.args.get('maxPynArea', '60평대이상')

    # 목적지: 직방 실거래가 API
    api_url = 'https://apis.zigbang.com/apt/locals/prices/on-danjis'
    
    # 봇(Bot) 차단 방지용 변장 헤더
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
        'Accept': 'application/json',
    }
    
    params = {
        'minPynArea': min_area,
        'maxPynArea': max_area,
        'geohash': geohash
    }

    try:
        # 직방 서버에 데이터 요청 (크롤링 기술)
        response = requests.get(api_url, params=params, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            # 우리가 지도를 그리는 데 필요한 아파트 좌표, 이름, 가격 정보만 정제하여 반환합니다.
            filtered_data = data.get('filtered', [])
            
            result_list = []
            for item in filtered_data:
                price_info = item.get('price', {})
                sales_info = price_info.get('sales', {}) or {}
                
                result_list.append({
                    'id': item.get('id'),
                    'name': item.get('name'),
                    'lat': item.get('lat'),
                    'lng': item.get('lng'),
                    '세대수': item.get('총세대수'),
                    '준공일': item.get('사용승인일'),
                    '매매평균가': sales_info.get('avg', 0) # 값이 없으면 0
                })
                
            # 프론트엔드에 깔끔한 JSON 문서 전달
            return jsonify({'status': 'success', 'data': result_list})
        else:
            return jsonify({'status': 'error', 'message': f'직방 API 에러: {response.status_code}'}), 500

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

if __name__ == '__main__':
    # Flask 백엔드 서버는 5000번 포트에서 가동 (프론트엔드 8000번 포트와 분리)
    print("🚀 프롭테크 백엔드 파이썬 서버 기동 완료 (http://localhost:5000)")
    app.run(host='0.0.0.0', port=5000, debug=False)
