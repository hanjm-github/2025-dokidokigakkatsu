from instagrapi import Client
from instagrapi.mixins.challenge import ChallengeChoice
import imaplib, email, re
import requests
import time
from datetime import datetime
import random
import json
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

CHALLENGE_EMAIL = os.getenv('CHALLENGE_EMAIL')
CHALLENGE_PASSWORD = os.getenv('CHALLENGE_PASSWORD')

IG_USERNAME = os.getenv('IG_USERNAME')
IG_PASSWORD = os.getenv('IG_PASSWORD')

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

cl = Client(settings)
cl.challenge_code_handler = challenge_code_handler
cl.login(IG_USERNAME, IG_PASSWORD)

questions = [
    "1. 얼굴 사진 보내주세요!",
    "2. 키/체형을 알려주세요!",
    "3. MBTI가 뭔가요?",
    "4. 생일은 언제인가요?",
    "5. 취미는 뭔가요?",
    "6. 이상형은?",
    "7. 짜장면 vs 짬뽕?",
    "8. 베라 최애 맛은?",
    "9. 가장 최악인 쌤은?",
    "10. 오늘 하루는 어땠나요?",
    "11. 좋아하는 영화/드라마/노래/음식은?",
    "12. 각자가 어떤 것 같나요?",
]

SAVE_PATH = "tmp/participants.json"

class Participant:
    def __init__(self, name, grade, gender, user_id):
        self.name = name
        self.grade = grade
        self.gender = gender
        self.user_id = user_id
        self.matched = False
        self.prev_matches = set()
        self.want_rematch = False

    def to_dict(self):
        return {
            "name": self.name,
            "grade": self.grade,
            "gender": self.gender,
            "user_id": self.user_id,
            "matched": self.matched,
            "prev_matches": list(self.prev_matches),
            "want_rematch": self.want_rematch,
        }

    @staticmethod
    def from_dict(data):
        p = Participant(data["name"], data["grade"], data["gender"], data["user_id"])
        p.matched = data["matched"]
        p.prev_matches = set(data["prev_matches"])
        p.want_rematch = data["want_rematch"]
        return p

# 참가자 정보 불러오기
def load_participants():
    if not os.path.exists(SAVE_PATH):
        return []
    with open(SAVE_PATH, "r") as f:
        data = json.load(f)
        return [Participant.from_dict(p) for p in data]

# 참가자 정보 저장
def save_participants(participants):
    with open(SAVE_PATH, "w") as f:
        json.dump([p.to_dict() for p in participants], f)

# DM 파싱
def parse_application(dm_text, user_id):
    name_match = re.search(r"이름\s*:\s*(.+)", dm_text)
    grade_match = re.search(r"학년\s*:\s*(\d+)학년", dm_text)
    gender_match = re.search(r"성별\s*:\s*(남자|여자)", dm_text)

    if name_match and grade_match and gender_match:
        name = name_match.group(1).strip()
        grade = grade_match.group(1).strip()
        gender = gender_match.group(1).strip()
        return Participant(name, grade, gender, user_id)
    return None

# DM 읽고 분류 / 재매칭 처리
def check_dms(cl, participants):
    inbox = cl.direct_threads(amount=20)
    for thread in inbox:
        messages = cl.direct_messages(thread.id, amount=10)
        time.sleep(random.randint(1, 10)+random.random())
        for message in reversed(messages):

            if message.text == None:
                continue

            text = message.text.strip()
            user_id = message.user_id
            participant = next((p for p in participants if p.user_id == user_id), None)

            if text.startswith("이름") and not participant:
                parsed = parse_application(text, user_id)
                if parsed:
                    participants.append(parsed)

            elif text == "!재매칭" and participant:
                participant.want_rematch = True

    save_participants(participants)
    #print(f"디엠 읽기 성공! : {participants}")

# 매칭
def match_participants(participants):
    matched_pairs = []
    girls = [p for p in participants if p.gender == "여자" and not p.matched]
    boys = [p for p in participants if p.gender == "남자" and not p.matched]

    random.shuffle(girls)
    random.shuffle(boys)

    while girls and boys:
        girl = girls.pop()
        boy = boys.pop()
        girl.matched = True
        boy.matched = True
        girl.prev_matches.add(boy.user_id)
        boy.prev_matches.add(girl.user_id)
        matched_pairs.append((girl, boy))

    if len(girls) >= 6:
        while len(girls) >= 2:
            g1 = girls.pop()
            g2 = girls.pop()
            g1.matched = True
            g2.matched = True
            g1.prev_matches.add(g2.user_id)
            g2.prev_matches.add(g2.user_id)
            matched_pairs.append((g1, g2))

    return matched_pairs

# 재매칭 요청
def rematch(participants):
    want_rematcher_list = [p for p in participants if p.want_rematch]
    rematched_pairs = []
    for want_rematcher in want_rematcher_list:
        want_rematcher.matched = False  # 재매칭 강제 허용
        potential = [
            p for p in participants
            if not p.matched and p.user_id != want_rematcher.user_id and p.user_id not in want_rematcher.prev_matches
        ]
        potential.extend([p for p in participants if p.matched and p.want_rematch and p.user_id != want_rematcher.user_id and p.user_id not in want_rematcher.prev_matches])
        if potential:
            new = random.choice(potential)
            want_rematcher.prev_matches.add(new.user_id)
            new.prev_matches.add(want_rematcher.user_id)
            want_rematcher.matched = True
            want_rematcher.want_rematch = False
            new.want_rematch = False
            new.matched = True
            rematched_pairs.append((want_rematcher, new))

    return rematched_pairs

# 단뎀 생성 / 질문 전송
async def create_group_chat(cl, bot_user_id, user1, user2, delay):
    await asyncio.sleep(delay)
    await asyncio.sleep(random.randint(1,3)+random.random())

    print(f"{datetime.now()} : 매칭 완료 {user1.user_id}, {user2.user_id}")

    cl.direct_send("✨ 도키도키한 소개팅이 시작되었습니다! ✨(재매칭을 원할 경우 개인적으로 dm 보내주세요.)"+'\n'+str(datetime.now()), user_ids=[bot_user_id, user1.user_id, user2.user_id])

    group = cl.direct_thread_by_participants(user_ids=[bot_user_id, user1.user_id, user2.user_id])
    thread_id = group.get('thread', {}).get('thread_id')

    for q in questions:
        try:
            thread_info = cl.direct_thread(thread_id)
            users = getattr(thread_info, 'users', [])
            if len(users) < 2:
                break
            cl.direct_send(q+'\n'+str(datetime.now()), thread_ids=[thread_id])
            await asyncio.sleep(420+random.random()+random.randint(1,3))
        except Exception as e:
            print(f"{datetime.now()} : 질문 전송 오류 {e} / {user1.user_id}, {user2.user_id}")
            break

async def update_participants(participants):
    await asyncio.sleep(5400 + random.random() + random.randint(1,19))
    print(f"{datetime.now()} : 명단 업데이트 시작")
    check_dms(cl, participants)

async def main():
    participants = load_participants()

    new_matches = match_participants(participants)
    #print(new_matches)
    re_matches = rematch(participants)
    #print(re_matches)
    matches = new_matches + re_matches
    #print(matches)

    save_participants(participants)

    await asyncio.gather(*[create_group_chat(cl, cl.user_id, u1, u2, i*60) for i, (u1, u2) in enumerate(matches)], update_participants(participants))

async def loop():
    while True:
        await main()

asyncio.run(loop())
