from instagrapi import Client
from instagrapi.mixins.challenge import ChallengeChoice
import imaplib, email, re
import requests
import time
from datetime import datetime, timedelta
from PIL import Image, ImageFont, ImageDraw
from random import *
import xmltodict
import json
import os
from dotenv import load_dotenv

load_dotenv()

CHALLENGE_EMAIL = os.getenv('CHALLENGE_EMAIL')
CHALLENGE_PASSWORD = os.getenv('CHALLENGE_PASSWORD')

IG_USERNAME = os.getenv('IG_USERNAME')
IG_PASSWORD = os.getenv('IG_PASSWORD')

API_KEY = os.getenv('API_KEY') # NEIS API Key
ATPT_OFCDC_SC_CODE = os.getenv('ATPT_OFCDC_SC_CODE')
SD_SCHUL_CODE = os.getenv('SD_SCHUL_CODE')

keys = os.getenv('keys') # datagokr api key

settings = {
    "uuids": {
        'phone_id': os.getenv('phone_id'),
        'uuid': os.getenv('uuid'),
        'client_session_id': os.getenv('client_session_id'),
        'advertising_id': os.getenv('advertising_id'),
        'android_device_id': os.getenv('android_device_id')
    },
    "device_settings": {
        "app_version": "379.1.0.43.80",
        "android_version": 34,
        "android_release": "14",
        "dpi": "640dpi",
        "resolution": "1440x2988",
        "manufacturer": "samsung",
        "device": "b0q",
        "model": "SM-908N",
        "cpu": "qcom",
        "version_code": "731638302"
    },
    "user_agent": "Instagram 379.1.0.43.80 Android (34/14; 640dpi; 1440x2988; samsung; SM-S908N; b0q; qcom; ko_KR; 731638302; IABMV/1)",
    "country": "KR",
    "country_code": 82,
    "locale": "ko_KR",
    "timezone_offset": 32400
}

today = datetime.now()
YYYY = today.strftime("%Y")
MM = today.strftime("%m")
DD = today.strftime("%d")
DATE = YYYY + MM + DD


def challenge_code_handler(username, choice):
    if choice == ChallengeChoice.EMAIL:
        return get_code_from_email(username)
    return False


def get_code_from_email(username):
    mail = imaplib.IMAP4_SSL("imap.gmail.com")
    mail.login(CHALLENGE_EMAIL, CHALLENGE_PASSWORD)
    mail.select("inbox")

    result, data = mail.search(None, "(UNSEEN)")
    ids = data.pop().split()

    for num in reversed(ids):
        mail.store(num, "+FLAGS", "\\Seen")
        result, data = mail.fetch(num, "(RFC822)")
        msg = email.message_from_string(data[0][1].decode())
        payloads = msg.get_payload()

        if not isinstance(payloads, list):
            payloads = [msg]

        for payload in payloads:
            body = payload.get_payload(decode=True).decode()
            if "<div" not in body:
                continue

            match = re.search(">([^>]*?({u})[^<]*?)<".format(u=username), body)
            if not match:
                continue

            match = re.search(r">(\d{6})<", body)
            if not match:
                continue

            code = match.group(1)
            if code:
                return code

    return False


def loadfont(fontsize):
    ttf = os.getenv('ttf')
    return ImageFont.truetype(font=ttf, size=fontsize)


def process_meal_text(meal_raw, emoji=True):
    emojis = ['🍽️', '🥗', '🍗', '🍛', '🍜', '🍙', '🍕', '🥘', '🥪', '🍞']
    meal_lines = meal_raw.split('\n')
    cleaned_lines = []

    for line in meal_lines:
        line = re.sub(r"[^)]*", "", line)
        line = re.sub(r"^\s*\d+[\.]\s*", "", line)
        line = re.sub(r"\([0-9\.]+\)", "", line)
        line = line.strip()
        if line:
            cleaned_lines.append(line)

    shuffle(cleaned_lines)
    if emoji == True:
        for i in range(len(cleaned_lines)):
            if random() < 0.7:
                cleaned_lines[i] += ' ' + choice(emojis)

    return '\n'.join(cleaned_lines)


school_meals = ""

try:
    url = (
        f"https://open.neis.go.kr/hub/mealServiceDietInfo"
        f"?ATPT_OFCDC_SC_CODE={ATPT_OFCDC_SC_CODE}"
        f"&SD_SCHUL_CODE={SD_SCHUL_CODE}"
        f"&Type=json&MLSV_YMD={DATE}&KEY={API_KEY}"
    )
    res = requests.get(url, timeout=30)
    data = res.json()
    meal_raw = data['mealServiceDietInfo'][1]['row'][0]['DDISH_NM']
    school_meals = process_meal_text(meal_raw.replace('<br/>', '\n'))

except Exception as err:
    print("급식 불러오기 오류:", err)

msg = (
    f"{YYYY}년 {MM}월 {DD}일, 오늘의 급식 🍱✨\n\n{school_meals}"
    if school_meals
    else f"{YYYY}년 {MM}월 {DD}일, 오늘의 급식 정보가 없어요 😰"
)

try:
    url = (
        f"https://open.neis.go.kr/hub/SchoolSchedule"
        f"?ATPT_OFCDC_SC_CODE={ATPT_OFCDC_SC_CODE}"
        f"&SD_SCHUL_CODE={SD_SCHUL_CODE}"
        f"&Type=json"
        f"&KEY={API_KEY}"
        f"&AA_FROM_YMD={DATE}"
    )
    res = requests.get(url, timeout=30)
    data = res.json()

    schedules = []

    for i in data['SchoolSchedule'][1]['row']:
        if i['EVENT_NM'] != '토요휴업일':
            schedules.append({'EVENT_NM':i['EVENT_NM'],
                              'AA_YMD':datetime.strptime(i['AA_YMD'], '%Y%m%d'),
                              'ONE_GRADE_EVENT_YN':i['ONE_GRADE_EVENT_YN'],
                              'TW_GRADE_EVENT_YN':i['TW_GRADE_EVENT_YN'],
                              'THREE_GRADE_EVENT_YN':i['THREE_GRADE_EVENT_YN']})


except Exception as e:
    print("학사 일정 불러오기 오류:", e)

def get_current_date_string():
    current_date = datetime.now().date()
    return current_date.strftime("%Y%m%d")

def get_current_hour_string():
    now = datetime.now()
    if now.minute<45: # base_time와 base_date 구하는 함수
        if now.hour==0:
            base_time = "2330"
        else:
            pre_hour = now.hour-1
            if pre_hour<10:
                base_time = "0" + str(pre_hour) + "30"
            else:
                base_time = str(pre_hour) + "30"
    else:
        if now.hour < 10:
            base_time = "0" + str(now.hour) + "30"
        else:
            base_time = str(now.hour) + "30"

    return base_time

def weather_now():
    # 값 요청 (웹 브라우저 서버에서 요청 - url주소와 파라미터)
    url = 'http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getUltraSrtNcst'
    params = {'serviceKey': keys,
              'pageNo': '1',
              'numOfRows': '1000',
              'dataType': 'XML',
              'base_date': get_current_date_string(),
              'base_time': get_current_hour_string(),
              'nx': '100',
              'ny': '84'}
    res = requests.get(url, params = params)

    #XML -> 딕셔너리
    xml_data = res.text
    dict_data = xmltodict.parse(xml_data)

    #값 가져오기
    weather_data = dict()
    for item in dict_data['response']['body']['items']['item']:
        # 기온
        if item['category'] == 'T1H':
            weather_data['tmp'] = item['obsrValue']
        # 습도
        if item['category'] == 'REH':
            weather_data['hum'] = item['obsrValue']
        # 1시간 강수량
        if item['category'] == 'RN1':
            weather_data['rain'] = item['obsrValue']

    str_sky = "(기상청)범서 현재 날씨, "
    if weather_data['tmp'] != None:
        str_sky = str_sky + "기온 : " + weather_data['tmp'] + ' C, '
    if weather_data['hum'] != None:
        str_sky = str_sky + "습도 : " + weather_data['hum'] + ' %, '
    if weather_data['rain'] != None:
        str_sky = str_sky + "한 시간 강수량 : " + weather_data['rain'] + 'mm'

    return str_sky

def weather_12():
    # 값 요청 (웹 브라우저 서버에서 요청 - url주소와 파라미터)
    url = 'http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst'
    params = {'serviceKey': keys,
              'pageNo': '1',
              'numOfRows': '1000',
              'dataType': 'XML',
              'base_date': get_current_date_string(),
              'base_time': '0200',
              'nx': '100',
              'ny': '84'}
    res = requests.get(url, params = params, timeout = 30)

    #XML -> 딕셔너리
    xml_data = res.text
    dict_data = xmltodict.parse(xml_data)

    # 데이터가 담긴 리스트를 예시로 `data`라고 가정
    filtered = [item for item in dict_data['response']['body']['items']['item'] if item['fcstTime'] == '1200' and item['fcstDate'] == get_current_date_string()]

    #값 가져오기
    weather_data = dict()
    for item in filtered:
        # 1시간 기온
        if item['category'] == 'TMP':
            weather_data['tmp'] = item['fcstValue']
        if item['category'] == 'REH':
            weather_data['hum'] = item['fcstValue']
        if item['category'] == 'POP':
            weather_data['pop'] = item['fcstValue']
        # 하늘상태: 맑음(1) 구름많은(3) 흐림(4)
        if item['category'] == 'SKY':
            weather_data['sky'] = item['fcstValue']
        # 강수형태: 없음(0), 비(1), 비/눈(2), 눈(3), 빗방울(5), 빗방울눈날림(6), 눈날림(7)
        if item['category'] == 'PTY':
            weather_data['sky2'] = item['fcstValue']

    str_sky = "범서 오후 12시 날씨 : "
    if weather_data['sky'] != None or weather_data['sky2'] != None:
        if weather_data['sky2'] == '0':
            if weather_data['sky'] == '1':
                str_sky = str_sky + "맑음"
            elif weather_data['sky'] == '3':
                str_sky = str_sky + "구름많음"
            elif weather_data['sky'] == '4':
                str_sky = str_sky + "흐림"
        elif weather_data['sky2'] == '1':
            str_sky = str_sky + "비"
        elif weather_data['sky2'] == '2':
            str_sky = str_sky + "비와 눈"
        elif weather_data['sky2'] == '3':
            str_sky = str_sky + "눈"
        elif weather_data['sky2'] == '5':
            str_sky = str_sky + "빗방울이 떨어짐"
        elif weather_data['sky2'] == '6':
            str_sky = str_sky + "빗방울과 눈이 날림"
        elif weather_data['sky2'] == '7':
            str_sky = str_sky + "눈이 날림"
        str_sky = str_sky + ", "
    if weather_data['tmp'] != None:
        str_sky = str_sky + "1시간 기온 : " + weather_data['tmp'] + ' C, '
    if weather_data['hum'] != None:
        str_sky = str_sky + "습도 : " + weather_data['hum'] + ' %, '
    if weather_data['pop'] != None:
        str_sky = str_sky + "강수확률 : " + weather_data['pop'] + ' %, '

    return str_sky

def weather_16():
    # 값 요청 (웹 브라우저 서버에서 요청 - url주소와 파라미터)
    url = 'http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst'
    params = {'serviceKey': keys,
              'pageNo': '1',
              'numOfRows': '1000',
              'dataType': 'XML',
              'base_date': get_current_date_string(),
              'base_time': '0200',
              'nx': '100',
              'ny': '84'}
    res = requests.get(url, params = params, timeout = 30)

    #XML -> 딕셔너리
    xml_data = res.text
    dict_data = xmltodict.parse(xml_data)

    # 데이터가 담긴 리스트를 예시로 `data`라고 가정
    filtered = [item for item in dict_data['response']['body']['items']['item'] if item['fcstTime'] == '1600' and item['fcstDate'] == get_current_date_string()]

    #값 가져오기
    weather_data = dict()
    for item in filtered:
        # 1시간 기온
        if item['category'] == 'TMP':
            weather_data['tmp'] = item['fcstValue']
        if item['category'] == 'REH':
            weather_data['hum'] = item['fcstValue']
        if item['category'] == 'POP':
            weather_data['pop'] = item['fcstValue']
        # 하늘상태: 맑음(1) 구름많은(3) 흐림(4)
        if item['category'] == 'SKY':
            weather_data['sky'] = item['fcstValue']
        # 강수형태: 없음(0), 비(1), 비/눈(2), 눈(3), 빗방울(5), 빗방울눈날림(6), 눈날림(7)
        if item['category'] == 'PTY':
            weather_data['sky2'] = item['fcstValue']

    str_sky = "범서 오후 4시 날씨 : "
    if weather_data['sky'] != None or weather_data['sky2'] != None:
        if weather_data['sky2'] == '0':
            if weather_data['sky'] == '1':
                str_sky = str_sky + "맑음"
            elif weather_data['sky'] == '3':
                str_sky = str_sky + "구름많음"
            elif weather_data['sky'] == '4':
                str_sky = str_sky + "흐림"
        elif weather_data['sky2'] == '1':
            str_sky = str_sky + "비"
        elif weather_data['sky2'] == '2':
            str_sky = str_sky + "비와 눈"
        elif weather_data['sky2'] == '3':
            str_sky = str_sky + "눈"
        elif weather_data['sky2'] == '5':
            str_sky = str_sky + "빗방울이 떨어짐"
        elif weather_data['sky2'] == '6':
            str_sky = str_sky + "빗방울과 눈이 날림"
        elif weather_data['sky2'] == '7':
            str_sky = str_sky + "눈이 날림"
        str_sky = str_sky + ", "
    if weather_data['tmp'] != None:
        str_sky = str_sky + "1시간 기온 : " + weather_data['tmp'] + ' C, '
    if weather_data['hum'] != None:
        str_sky = str_sky + "습도 : " + weather_data['hum'] + ' %, '
    if weather_data['pop'] != None:
        str_sky = str_sky + "강수확률 : " + weather_data['pop'] + ' %, '

    return str_sky


titlefontObj = loadfont(100)
target_img = Image.new('RGBA', [1080, 1920], (randint(0,255), randint(0,255), randint(0,255)))

#target_date = datetime(2025, 7, 3)
#d_day = str((target_date - today).days + 1)

target_date = schedules[0]['AA_YMD']
d_day = str((target_date - today).days + 1)

gradestr = []

if schedules[0]['ONE_GRADE_EVENT_YN'] == 'Y':
    gradestr.append(1)
if schedules[0]['TW_GRADE_EVENT_YN'] == 'Y':
    gradestr.append(2)
if schedules[0]['THREE_GRADE_EVENT_YN'] == 'Y':
    gradestr.append(3)


haksa_text = (
    f"다음 학사일정: "
    f"\n"
    f"{schedules[0]['EVENT_NM']}"
    f"({schedules[0]['AA_YMD'].strftime('%m')}/{schedules[0]['AA_YMD'].strftime('%d')})"
    f"{gradestr}"
    f"\n"
    f"D-"
    f"{d_day}"
)

title_text = (
    f"{schedules[0]['EVENT_NM']}까지: D-{d_day}"
    f"\n\n{MM}월{DD}일 급식"
    f"\n\n{process_meal_text(meal_raw.replace('<br/>', '\n'), emoji=False)}"
)

out_img = ImageDraw.Draw(target_img)
out_img.text(xy=(50, 50), text=title_text, fill=(237, 230, 211), font=titlefontObj, stroke_width=30, stroke_fill=(0,0,0))

img_path = "tmp/gen.png"
target_img.save(img_path)
#target_img.save('tmp/gen.png')

cl = Client(settings)
cl.challenge_code_handler = challenge_code_handler
cl.login(IG_USERNAME, IG_PASSWORD)

#time.sleep(randint(2,5))

#followers = cl.user_followers(cl.user_id)

time.sleep(randint(39, 49))
time.sleep(random())
cl.photo_upload_to_story(img_path)
#cl.photo_upload_to_story('tmp/gen.png')

f = open(os.getenv('myeong'), 'r', encoding='utf-8') # 명언이 담겨있는 텍스트 파일
myeong = f.readlines()

f = open(os.getenv('myeong_rare'), 'r', encoding='utf-8') # 명언이 담겨 있는 텍스트 파일, 낮은 확률로 출현
myeong_rare = f.readlines()

f = open(os.getenv('norae'), 'r', encoding='utf-8') # 노래 추천이 담겨있는 텍스트 파일
norae = f.readlines()

weather12 = weather_12()
weather16 = weather_16()



if os.path.exists('unsent_followers.json'):
    with open('unsent_followers.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    followers = {username: user for username, user in data.items()}
else:
    followers = cl.user_followers(cl.user_id)
    pass


unsent_followers = dict(followers)




#for username, user in followers.items():
#for username, user in reversed(followers.items()):
for username, user in shuffle(followers.items()):
    try:
        dm_msg_lines = []

        msg = (
                f"{YYYY}년 {MM}월 {DD}일, 오늘의 급식 🍱✨\n\n{school_meals}"
                if school_meals
                else f"{YYYY}년 {MM}월 {DD}일, 오늘의 급식 정보가 없어요 😰"
        )

        school_meals = process_meal_text(meal_raw.replace('<br/>', '\n'))
        dm_msg_lines.append(f"{'오늘의 한마디: '+myeong[randint(0, len(myeong)-1)]}" if random() > 0.01 else f"{'오늘의 명언:'+myeong_rare[randint(0, len(myeong_rare)-1)]}")
        dm_msg_lines.append(f"\n\n{msg}\n\n")
        dm_msg_lines.append(f"{datetime.now()}")
        #dm_msg_lines.append(f"{weather_now()}")
        dm_msg_lines.append(f"{weather12}\n{weather16}")
        #dm_msg_lines.append(f"{weather_now()}\n{weather_12()}\n{weather_16()}")
        dm_msg_lines.append(haksa_text)

        if random() < 0.01:
            dm_msg_lines.append(f"{'오늘의 노래 추천:'+norae[randint(0, len(norae)-1)]}")

        shuffle(dm_msg_lines)

        dm_msg = '\n\n'.join(dm_msg_lines)

        time.sleep(randint(59, 87) + random())
        cl.direct_send(dm_msg, user_ids=[username])
        print(f"{datetime.now()} : {username} 한테 보냄")
        del unsent_followers[username]
    except Exception as e:
        print(f"{datetime.now()} : {username} 실패 - {e}")

        # 예외 발생 시 저장 (UserShort → dict로 변환)
        with open('unsent_followers.json', 'w', encoding='utf-8') as f:
            json.dump(
                {
                    username: {'pk': user.pk, 'username': user.username}
                    for username, user in unsent_followers.items()
                },
                f, ensure_ascii=False, indent=2
            )
        break

if not unsent_followers and os.path.exists('unsent_followers.json'):
    os.remove('unsent_followers.json')
    print("모든 DM 전송 완료. 실패 목록 파일 삭제됨.")
