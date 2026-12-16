import streamlit as st
import pandas as pd
import os
import re
from html import escape
from urllib.parse import quote

# ─── 1. 구글 시트 데이터 로드 ───
SHEET_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSDxJ4wueTgRCsj36rDDw85VryB9To0yJ3gVQEcgrCqBE5uw89hboJdWJstpn3NuaLqT8ubarHcAumz/pub?output=csv"

try:
    df = pd.read_csv(SHEET_URL, dtype=str).fillna("")
    for col in df.columns:
        df[col] = df[col].astype(str).str.replace(r'\r+|\n+|\t+', ' ', regex=True).str.strip()

    idx_A = df.columns[0] # 번호 (A)
    idx_B = df.columns[1] # 학번 (B)
    idx_D = df.columns[3] # 이름 (D)
    idx_E = df.columns[4] # 소속 (E)
    idx_F = df.columns[5] # 직급 (F)
    idx_G = df.columns[6] # 전화번호 1 (G)
    idx_H = df.columns[7] # 전화번호(회사) (H)
    idx_I = df.columns[8] # 이메일 (I)

    # M열에 '숨김'이 적힌 회원은 주소록에서 제외
    if len(df.columns) > 12:
        idx_M = df.columns[12] # 비고/숨김 (M)
        df = df[~df[idx_M].str.contains("숨김", na=False)]

except Exception as e:
    st.error("구글 시트를 불러오는 중 오류가 발생했습니다. URL을 확인해주세요.")
    st.stop()

# ─── 2. 웹 화면 및 스마트폰 맞춤형 CSS 설정 ───
st.set_page_config(page_title="웅수회 회원수첩", layout="wide")

# 회원 카드는 Streamlit 위젯이 아니라 직접 만든 HTML(.mc-*)로 그린다.
# → Streamlit 버전이 바뀌어 내부 data-testid 이름이 달라져도 카드 배치가 깨지지 않는다.
st.markdown("""
    <style>
    /* 본문 최대 폭 (선택자가 안 맞게 되더라도 폭만 넓어질 뿐 카드 배치에는 영향 없음) */
    [data-testid="stMainBlockContainer"] { max-width: 1150px; padding-top: 3rem; padding-left: 12px; padding-right: 12px; }
    h1 { text-align: center; color: #1E3A8A; font-size: 25px !important; font-weight: bold; margin-bottom: 5px; }

    /* 카드 그리드: 모바일 1열 → 태블릿 2열 → PC 3열 */
    .mc-grid { display: grid; grid-template-columns: 1fr; gap: 14px; }
    @media (min-width: 640px) { .mc-grid { grid-template-columns: repeat(2, 1fr); } }
    @media (min-width: 960px) { .mc-grid { grid-template-columns: repeat(3, 1fr); } }

    /* 카드: 왼쪽 사진, 오른쪽 정보 (모바일에서도 가로 배치 유지), 높이는 같은 줄끼리 동일 */
    .mc-card {
        display: flex; gap: 12px; align-items: flex-start;
        border: 1px solid #E5E7EB; border-radius: 14px; padding: 14px;
        background: #ffffff; box-shadow: 0px 3px 6px rgba(0, 0, 0, 0.05);
        min-height: 160px; box-sizing: border-box;
    }
    /* 모든 사진을 00번 규격과 동일한 명함 크기로 고정 및 자동 크롭 */
    .mc-photo {
        flex: 0 0 auto; width: 95px; height: 130px; object-fit: cover;
        border-radius: 8px; border: 1px solid #E5E7EB; background: #F3F4F6;
    }
    .mc-info { flex: 1 1 auto; min-width: 0; }
    .mc-name { font-size: 19px; font-weight: bold; color: #111827; }
    .mc-hakbun { font-size: 13px; color: #6B7280; }
    .mc-org { font-size: 14px; color: #4B5563; font-weight: 500; margin: 2px 0 10px; line-height: 1.4; }

    /* 전화·메일 버튼 (텍스트 가독성 중심) */
    .mc-btns { display: flex; flex-wrap: wrap; gap: 6px; }
    .mc-btn {
        display: inline-block; max-width: 100%; box-sizing: border-box;
        font-size: 12.5px; font-weight: bold; padding: 6px 9px;
        border: 1px solid #D1D5DB; border-radius: 6px;
        color: #111827 !important; text-decoration: none !important;
        white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .mc-btn:hover { border-color: #1E3A8A; color: #1E3A8A !important; }
    .mc-btn.mc-mail { flex: 1 1 100%; text-align: center; }
    .mc-empty { text-align: center; color: #6B7280; padding: 30px 0; }
    </style>
    """, unsafe_allow_html=True)

st.title("📱 웅수회 모바일 회원수첩")

# 상단 수정 링크 버튼
st.link_button("✏️ 회원정보 수정하기", "https://docs.google.com/spreadsheets/d/1_0vVmGeJw10j5jYJnoj7nmJExiS5xO3oT9UjScc811o/edit?gid=0#gid=0", width="stretch")

# 이름 검색창
search_query = st.text_input("🔍 이름으로 찾기", "", placeholder="회원 이름을 입력하세요...").strip()

if search_query:
    display_df = df[df[idx_D].str.contains(search_query, na=False, regex=False)]
else:
    display_df = df

# ─── 3. 사진 경로 및 회원 정제 ───
# 사진 파일 목록은 앱과 함께 배포된 photos 폴더에서 직접 읽는다.
# (예전에는 GitHub API로 목록을 받았는데, 호출 제한에 걸리면 전원 기본 사진으로 나오는 문제가 있었음)
# 이미지 자체는 raw.githubusercontent 주소로 브라우저가 직접 받아온다.
GITHUB_PHOTO_BASE_URL = "https://raw.githubusercontent.com/jeawon83-stack/woongsu/main/photos/"
PHOTO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos")
PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

def _normalize_key(base_name: str):
    """'05' -> '5' 처럼 앞자리 0을 없앤 숫자 형태 키를 반환. 숫자가 아니면 None."""
    try:
        return str(int(float(base_name.strip())))
    except (ValueError, AttributeError):
        return None

def get_photo_map():
    """
    photos 폴더 안에 실제로 존재하는 파일 목록을 읽어와서
    {회원번호 문자열: raw 이미지 URL} 형태의 매핑을 만든다.
    확장자(jpg/JPG/png/jpeg 등)와 대소문자, 앞자리 0 유무를 자동으로 흡수한다.
    같은 번호의 사진이 여러 장이면(예: 24.jpg, 24.jpeg) 파일명 순서상 앞의 것을 쓴다.
    """
    photo_map = {}
    try:
        fnames = sorted(os.listdir(PHOTO_DIR))
    except OSError:
        return photo_map  # 폴더를 못 읽으면 빈 매핑 -> 전원 기본 이미지로 대체됨

    for fname in fnames:
        base, ext = os.path.splitext(fname)
        if ext.lower() not in PHOTO_EXTS:
            continue
        base = base.strip()  # 확장자 제거한 파일명(=회원번호로 가정)
        raw_url = GITHUB_PHOTO_BASE_URL + quote(fname)

        photo_map.setdefault(base, raw_url)          # 원본 표기 그대로 ("05" 등)
        norm = _normalize_key(base)
        if norm is not None:
            photo_map.setdefault(norm, raw_url)      # 앞자리 0 없앤 표기 ("5")
    return photo_map

photo_map = get_photo_map()
DEFAULT_IMAGE_URL = photo_map.get("00", GITHUB_PHOTO_BASE_URL + "00.jpg")

valid_members = []
for index, row in display_df.iterrows():
    val_A = str(row[idx_A]).strip()
    if not val_A or val_A == "nan" or val_A == "":
        continue
    valid_members.append(row)

# ─── 4. 회원 카드 출력 (HTML 그리드) ───
def _clean(value):
    v = str(value).strip()
    return "" if v == "nan" else v

def _member_num(row):
    """A열 회원번호를 '5' 같은 문자열로 반환. 숫자가 아니면 '00'(기본 이미지)."""
    try:
        return str(int(float(row[idx_A])))
    except (ValueError, TypeError, OverflowError):
        return "00"

def _tel_href(phone):
    """전화 링크용으로 숫자만 남기고, 맨 앞의 + 하나만 허용한다. (예: '010-1234-5678' -> '01012345678')"""
    digits = re.sub(r"\D", "", phone)
    return ("+" + digits) if phone.lstrip().startswith("+") else digits

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

def member_card_html(row):
    num_A = _member_num(row)

    name = escape(_clean(row[idx_D]))
    hakbun = escape(_clean(row[idx_B]))
    sosok = escape(_clean(row[idx_E]))
    jikpup = escape(_clean(row[idx_F]))
    phone = _clean(row[idx_G])
    company_phone = _clean(row[idx_H])
    email = _clean(row[idx_I])

    # 사진 매칭: photos 폴더 실제 파일 목록(photo_map)에서 회원번호로 조회
    member_photo_url = escape(photo_map.get(num_A, DEFAULT_IMAGE_URL), quote=True)

    org = " · ".join(x for x in (sosok, jikpup) if x)
    buttons = []
    for icon, number in (("📞", phone), ("☎️", company_phone)):
        if not number:
            continue
        tel = _tel_href(number)
        if tel.lstrip("+"):
            buttons.append(f'<a class="mc-btn" href="tel:{escape(tel, quote=True)}">{icon} {escape(number)}</a>')
        else:  # 숫자가 없는 값(예: '없음')은 링크 없이 글자만 표시
            buttons.append(f'<span class="mc-btn">{icon} {escape(number)}</span>')
    if email:
        # 올바른 이메일 형식일 때만 메일 링크로 만든다 (mailto:에 ?cc= 등이 붙는 것 방지)
        if EMAIL_RE.fullmatch(email):
            buttons.append(f'<a class="mc-btn mc-mail" href="mailto:{escape(email, quote=True)}">✉️ {escape(email)}</a>')
        else:
            buttons.append(f'<span class="mc-btn mc-mail">✉️ {escape(email)}</span>')

    hakbun_html = f' <span class="mc-hakbun">({hakbun})</span>' if hakbun else ""
    org_html = f'<div class="mc-org">🏢 {org}</div>' if org else ""
    return (
        '<div class="mc-card">'
        f'<img class="mc-photo" src="{member_photo_url}" alt="{name}" loading="lazy">'
        '<div class="mc-info">'
        f'<div><span class="mc-name">{name}</span>{hakbun_html}</div>'
        f'{org_html}'
        f'<div class="mc-btns">{"".join(buttons)}</div>'
        '</div></div>'
    )

if valid_members:
    st.html('<div class="mc-grid">' + "".join(member_card_html(r) for r in valid_members) + '</div>')
else:
    st.html('<div class="mc-empty">검색 결과가 없습니다.</div>')

# ─── 5. 사진 매칭 진단 패널 (평소엔 접혀 있음, 관리 편의용) ───
with st.expander("🛠️ 사진 매칭 확인 (관리자용)"):
    if not photo_map:
        st.warning("photos 폴더에서 사진 목록을 읽지 못했습니다. 저장소에 photos 폴더가 있는지 확인해주세요.")
    else:
        unmatched = [
            f"{str(r[idx_D]).strip()} ({_member_num(r)})"
            for r in valid_members
            if _member_num(r) not in photo_map
        ]
        if unmatched:
            st.write(f"사진이 매칭되지 않아 기본 이미지로 표시된 회원 ({len(unmatched)}명):")
            st.write(", ".join(unmatched))
            st.caption("→ GitHub photos 폴더에 '회원번호.확장자' 형식(예: 36.jpg)으로 사진을 올리면 자동 반영됩니다.")
        else:
            st.success("전체 회원 사진이 정상적으로 매칭되었습니다.")
