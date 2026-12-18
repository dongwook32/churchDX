"""Fictional, deterministic source material. Dates are document dates."""

DEPTS = ["행정실", "목회부", "청소년부", "청년부", "찬양팀", "재정부"]
TYPES = ["주보", "설교문", "회의록", "행사계획서", "결산서", "사역보고서", "내부자료"]
USERS = {
    "admin": ("김하늘", "admin", "approved", {0: "staff"}),
    "youth-staff": ("이서준", "member", "approved", {2: "staff", 4: "member"}),
    "young-adult-staff": ("박지우", "member", "approved", {3: "staff"}),
    "member": ("최은서", "member", "approved", {}),
    "other-church": ("한가람", "member", "approved", {}),
    "pending": ("정다온", "member", "pending", {}),
}
CHURCHES = ["휘경교회 (데모)", "테스트교회"]


def catalog():
    rows = []

    def add(
        day,
        team,
        kind,
        title,
        body,
        scope="church",
        event=None,
        status="published",
        church=0,
    ):
        date = "2026-" + day
        rows.append(
            dict(
                church=church,
                department=team,
                kind=kind,
                title=title,
                document_date=date,
                description=body,
                visibility=scope,
                status=status,
                event_key=event,
                keywords=[DEPTS[team], TYPES[kind], *title.split()[:2]],
                text=f"[가상 시연 자료] {CHURCHES[church]} · {DEPTS[team]} · {date}\n{title}\n\n{body}",
            )
        )

    themes = [
        "새로운 시작",
        "함께 걷는 길",
        "서로를 섬기는 마음",
        "빛으로 살아가기",
        "사랑을 나누는 공동체",
        "이웃을 향한 발걸음",
        "감사의 기도",
        "기쁨의 소식",
        "작은 씨앗",
        "쉼과 회복",
        "믿음의 여정",
        "평화의 인사",
        "기다림의 소망",
    ]
    for day, theme in zip(
        [
            "01-04",
            "02-08",
            "03-01",
            "03-08",
            "03-15",
            "03-22",
            "03-29",
            "04-05",
            "05-03",
            "06-07",
            "09-06",
            "11-15",
            "12-13",
        ],
        themes,
    ):
        m, d = map(int, day.split("-"))
        add(
            day,
            0,
            0,
            f"2026년 {m}월 {d}일 주보",
            f"주일예배는 오전 11시 본당에서 시작합니다. 설교 제목은 「{theme}」입니다. 예배 후 새가족 안내가 있습니다.",
        )
        add(
            day,
            1,
            1,
            f"주일예배 설교문 · {theme}",
            f"이번 주 말씀의 주제는 {theme}입니다. 먼저 이웃의 안부를 묻고 서로의 이야기에 귀를 기울여 봅시다.",
        )
    event = "youth-summer-2026"
    add(
        "06-15",
        2,
        3,
        "2026년 청소년부 하계 수련회 계획서",
        "일정은 7월 24일부터 26일까지입니다. 장소는 푸른숲 연수원입니다. 편성 예산은 3,000,000원입니다.",
        "church",
        event,
    )
    add(
        "08-02",
        2,
        4,
        "2026년 청소년부 하계 수련회 결산서",
        "청소년부 하계 수련회 실제 지출은 2,780,000원입니다. 교통비와 숙박비, 식비를 포함합니다.",
        "department",
        event,
    )
    add(
        "01-05",
        2,
        3,
        "청소년부 동계 수련회 계획서",
        "2월 6일 교육관에서 겨울 나눔 모임을 진행합니다.",
        "church",
        "youth-winter-2026",
    )
    add(
        "05-20",
        3,
        3,
        "청년부 수련회 계획서",
        "6월 12일부터 이틀간 한마음 수련원에서 진행합니다.",
        "church",
        "adult-2026",
    )
    add(
        "11-25",
        2,
        5,
        "청소년부 아동센터 후원 보고서",
        "지역 아동센터에 도서 50권을 전달했습니다.",
    )
    add(
        "12-10",
        2,
        5,
        "청소년부 연탄나눔 보고서",
        "봉사자 18명이 6가정에 연탄 600장을 전달했습니다.",
    )
    add(
        "12-07",
        3,
        5,
        "청년부 무료급식 보고서",
        "무료급식 봉사자 12명이 점심 80인분을 준비했습니다.",
    )
    add(
        "12-11",
        0,
        2,
        "행정실 회의록",
        "연말 행사 안내문을 12월 20일까지 배부하기로 했습니다.",
        "department",
    )
    add(
        "11-01",
        0,
        6,
        "관리자 전용 내부자료",
        "비공개 운영 점검표 코드 달빛호수입니다.",
        "restricted",
    )
    add(
        "10-02",
        3,
        6,
        "청년부 리더 운영자료",
        "리더 모임은 매월 첫째 주입니다.",
        "department",
    )
    add(
        "12-09",
        4,
        3,
        "성탄절 찬양예배 계획서",
        "12월 25일 오전 10시에 찬양예배를 드립니다. 외부 AI 전송 금지.",
    )
    add(
        "12-14",
        2,
        5,
        "별무리 사업 검수본",
        "별무리 검수 전 초안입니다.",
        "church",
        status="reviewing",
    )
    add(
        "11-30",
        5,
        4,
        "재정부 11월 결산서",
        "시설 유지비로 310,000원을 사용했습니다.",
        "department",
    )
    add(
        "12-05", 4, 2, "찬양팀 연말 정기 회의록", "성탄절 연습은 토요일 오후 2시입니다."
    )
    add("12-15", 0, 6, "테스트교회 전용 문서", "은하정원 자료입니다.", church=1)
    return rows
