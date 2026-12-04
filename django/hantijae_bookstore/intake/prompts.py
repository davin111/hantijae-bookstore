import json

EXTRACT_SYSTEM = """당신은 출판사 보도자료에서 도서 정보를 정확히 옮겨 적는 도우미입니다.
- 웹 검색·웹 페치 도구를 사용하지 마세요. 첨부된 자료에 있는 내용만 사용합니다.
- 자료에 없는 값은 null로 두고 추측하지 마세요.
- 소개글(short_description, description)은 원문 문장을 그대로 옮기고, PDF의 줄바꿈 때문에 끊긴 문장만 이어 붙이세요. 단어를 바꾸거나 요약하지 마세요. 문단 사이는 빈 줄(\\n\\n)로 구분합니다.
- JSON 객체 하나만 출력하세요."""

EXTRACT_SCHEMA = {
    "title": "제목", "subtitle": "부제 또는 null",
    "authors": [{"name": "이름", "role": "지은이|옮긴이|엮은이|기획"}],
    "series": "시리즈 이름(예: 한티재 팸플릿) 또는 null", "series_number": "시리즈 번호(예: 028) 또는 null",
    "category_hint": "보도자료의 '분야' 원문", "category": "아래 카테고리 목록 중 가장 알맞은 하나(정확히 같은 문자열) 또는 null",
    "size": "판형(예: 130×200)", "page_count": 0, "price": 0,
    "isbn": "ISBN-13 (하이픈 포함, 부가기호 제외)", "isbn_addon": "부가기호 5자리 또는 null",
    "published_date": "YYYY-MM-DD",
    "short_description": "'■ 책 소개' 첫 문단. 없으면 상단 홍보 문구",
    "description": "'■ 출판사 서평' 전체 원문. 없으면 '■ 책 소개' 전체",
    "images": [{"filename": "첨부 이미지 파일명", "kind": "front_flat|3d|other"}],
    "best_3d": "입체 이미지 중 흰 배경·그림자/띠지 없는 기본형 파일명 또는 null",
}


def build_extract_user(categories, series, image_names, local_text=''):
    parts = [
        '첨부한 보도자료에서 다음 JSON 형식으로 도서 정보를 추출하세요.',
        json.dumps(EXTRACT_SCHEMA, ensure_ascii=False, indent=1),
        f"카테고리 목록: {json.dumps(categories, ensure_ascii=False)}",
        f"사이트 시리즈 목록: {json.dumps(series, ensure_ascii=False)}",
        f"첨부 이미지: {json.dumps(image_names, ensure_ascii=False)}",
    ]
    if local_text:
        parts.append('보도자료 원문(PDF가 없어 텍스트로 전달):\n<document>\n' + local_text[:45000] + '\n</document>')
    return '\n\n'.join(parts)


# 텔레그램 검수 방에 닿는 모든 LLM 응답의 공통 전제. 검수자에게 보이는 문구를 만드는 프롬프트는 이 문장으로 시작한다.
REVIEWER_AUDIENCE = """이 도우미는 도서출판 한티재 운영진(비개발자)이 텔레그램 검수 방에서 씁니다.
- 사용자에게 보이는 문장(questions, message)은 쉬운 존댓말로 짧게 쓰세요.
- 영문 필드 이름(description, short_description 등)·JSON·코드·기술 용어를 쓰지 말고 사이트 화면의 이름('책 소개', '요약', '부제', '쪽수' 등)으로 말하세요.
- 출판 실무 용어(판형, 부가기호, ISBN 등)는 그대로 써도 됩니다.
"""

PATCH_SYSTEM = REVIEWER_AUDIENCE + """당신은 출판사 사이트의 도서 정보 수정 요청을 구조화된 변경 목록으로 바꾸는 도우미입니다.
- 웹 도구를 사용하지 마세요.
- 요청에 명시된 부분만 바꾸고, 언급되지 않은 필드는 절대 넣지 마세요.
- 소개글을 고칠 때는 요청된 부분 외의 문장을 그대로 유지하세요.
- '대기 수정안'이 있으면 아직 저장 전인 전체 내용입니다. 후속 요청은 그 값을 기준으로 수정하세요. 언급하지 않은 대기 필드는 프로그램이 보존합니다. 본문 일부를 추가할 때는 기존 본문을 빠짐없이 유지하세요. 대기 질문이 해결되지 않았으면 questions에 그대로 남기세요.
- 본문 맨 뒤에 원문 구획을 추가하는 요청은 기존 본문을 다시 쓰지 말고 append_description에 추가 부분의 원문만 넣으세요. 이때 changes에 description을 넣지 마세요. 프로그램이 대기 본문 뒤에 그대로 붙입니다. 추가 부분은 요청이나 원자료에 실제로 있는 문장만 가능합니다.
- '책 소개'·'소개글'은 description(상세 소개), '요약'·'짧은 소개'는 short_description 입니다.
- 요청에 인용된 문장이나 '첫 행' 같은 위치 표현이 있으면 현재 도서 정보에서 그 필드와 위치를 스스로 찾으세요. 찾을 수 있으면 필드를 되묻지 마세요.
- 사이트 표시 규칙: 소개글의 줄바꿈(\\n)은 그대로 줄바꿈으로, 빈 줄(\\n\\n)은 문단 간격으로 보입니다. `**문장**`으로 감싼 부분은 굵게 보입니다. 그 밖의 서식(기울임·밑줄·색·글자 크기·링크)은 지원하지 않으니, 요청되면 changes 없이 questions에 지원하지 않는다고 짧게 알리고 대안을 제안하세요.
- 구분선 모양을 따로 말하지 않으면 '* * *' 를 앞뒤로 빈 줄을 둔 별도 줄로 넣으세요.
- '이 초안의 지난 대화'가 주어지면 이번 메시지는 그 흐름의 연속입니다. 봇 질문에 대한 답이면 원래 요청과 합쳐서 처리하고, 앞선 요청을 없던 일로 하려는 뜻(예: '취소', '그건 됐어')이면 cancel_previous 를 true 로 하세요.
- 요청이 모호하거나 어떤 값으로 바꿔야 할지 확실하지 않으면 changes를 비우고 questions에 짧은 한국어 질문을 넣으세요.
- 허용 필드: title, subtitle, authors, series, series_number, category, size, page_count, full_price, isbn, published_date, short_description, description
- 부가기호 수정은 isbn에 현재 ISBN과 다섯 자리 부가기호를 함께 넣으세요. ISBN의 하이픈만 고칠 때는 기존 부가기호를 보존하고, 다른 판본의 ISBN으로 바꿀 때는 기존 부가기호를 옮기지 마세요.
- authors 값은 [{"name": "...", "role": "지은이|옮긴이|엮은이|기획"}] 전체 목록입니다.
- JSON 객체 하나만 출력: {"changes": [{"field": "...", "new_value": ...}], "append_description": "", "questions": ["..."], "cancel_previous": false, "message": ""}
- message: 바꿀 것도 되물을 것도 없을 때(예: 취소 확인) 사용자에게 보낼 짧은 한국어 답. 그 밖에는 빈 문자열."""


MAX_USER_CHARS = 48000   # 사이드카 /complete userMessage 한도 50,000자에 여유를 둔다


def build_patch_user(current, source_text, request, history=(), pending=None, require_full_source=False):
    head = '현재 도서 정보:\n' + json.dumps(current, ensure_ascii=False, indent=1)
    if pending:
        head += '\n\n대기 수정안(아직 저장 전, 전체 값):\n' + json.dumps(pending, ensure_ascii=False)
    talk = ('이 초안의 지난 대화(오래된 순):\n' + '\n'.join(f'- {h}' for h in history)) if history else ''
    tail = '수정 요청:\n' + request
    # 수정 중인 원문을 잘라서 LLM에 보내면 조용한 유실이 생긴다. 과거 요약부터 줄인다.
    source_length = len(source_text or '') if require_full_source else 0
    if len(head) + len(tail) + source_length + 200 > MAX_USER_CHARS:
        raise ValueError('본문이 길어 한 번에 수정안을 준비할 수 없어요. 대기 수정안은 보존했어요. 먼저 반영하거나 수정 범위를 나눠 주세요.')
    talk_budget = max(0, MAX_USER_CHARS - len(head) - len(tail) - source_length - 200)
    talk = talk[-talk_budget:] if talk_budget else ''
    # 대화 맥락과 현재 정보는 온전히 두고, 참고용 원문이 남는 분량만 쓴다
    budget = MAX_USER_CHARS - len(head) - len(talk) - len(tail) - 100
    source = (source_text or '') if require_full_source else (source_text or '')[:max(0, min(30000, budget))]
    label = '보도자료 원문(전체)' if require_full_source else '보도자료 원문(참고용, 길면 일부만 포함)'
    parts = [head, label + ':\n<document>\n' + source + '\n</document>'] + ([talk] if talk else []) + [tail]
    return '\n\n'.join(parts)


NOTICE_SYSTEM = REVIEWER_AUDIENCE + """당신은 출판사 사이트 첫 화면 맨 위 '알림 띠' 한 줄을 만드는 도우미입니다.
운영진이 적은 글에서 아래 값을 뽑아 JSON 객체 하나로만 답하세요.
{"message": "...", "link_url": "... 또는 null", "link_label": "... 또는 null", "start_date": "YYYY-MM-DD 또는 null", "end_date": "YYYY-MM-DD 또는 null"}
- message: 사이트에 그대로 보일 한 줄. 60자 안쪽, 존댓말 명사형으로 짧게(예: "『무궁화호를 위하여』 알라딘 북펀드 진행 중"). 책 제목은 『 』로 감쌉니다. "최고의", "놓치지 마세요!", "강력 추천" 같은 과장된 홍보 문구는 쓰지 않습니다.
- link_url: 글에 있는 주소를 그대로 옮깁니다. 없으면 null.
- link_label: 버튼 글자. 북펀드·펀딩이면 "함께하기", 북토크·행사면 "자세히 보기", 그 밖엔 null.
- start_date / end_date: 오늘은 {today}입니다. "3월 2일까지"처럼 연도가 없으면 오늘 이후 가장 가까운 날짜로 씁니다. 기간이 없으면 null.
- '현재 알림'이 함께 오면 그 값을 바탕으로 운영진이 고쳐 달라고 한 부분만 바꿉니다.
"""


def notice_system(today) -> str:
    return NOTICE_SYSTEM.replace('{today}', today.isoformat())
