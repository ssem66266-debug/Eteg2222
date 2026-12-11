#CREDIT :- XHAMSTER.COM, @ARAFAT_FLEX, JONY SING
#ANY PROBLEM TG :- @ARAFAT_AHMED
from flask import Flask, request, jsonify, render_template_string, redirect, url_for, session, flash
import asyncio
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import binascii
import aiohttp
import requests
import json
import like_pb2
import uid_generator_pb2
import visit_count_pb2
from google.protobuf.message import DecodeError
from collections import OrderedDict
import hmac
import os

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")


# 🔢 Like limit tracking
daily_limit = 30
used_count = 0

# 🔑 API key (use ?key=@ARAFAT_FLEX)
API_KEY = os.getenv("API_KEY", "")


def key_ok(provided):
    return bool(API_KEY) and provided is not None and hmac.compare_digest(str(provided), API_KEY)


def load_tokens(region):
    try:
        if region == "IND":
            with open("token_ind.json", "r") as f:
                tokens = json.load(f)
        elif region in {"BR", "US", "SAC", "NA"}:
            with open("token_br.json", "r") as f:
                tokens = json.load(f)
        else:
            with open("token_bd.json", "r") as f:
                tokens = json.load(f)
        return tokens
    except Exception as e:
        app.logger.error(f"Error loading tokens for region {region}: {e}")
        return None


def encrypt_message(plaintext):
    try:
        key = b'Yg&tc%DEuh6%Zc^8'
        iv = b'6oyZDr22E3ychjM%'
        cipher = AES.new(key, AES.MODE_CBC, iv)
        padded_message = pad(plaintext, AES.block_size)
        encrypted_message = cipher.encrypt(padded_message)
        return binascii.hexlify(encrypted_message).decode('utf-8')
    except Exception as e:
        app.logger.error(f"Error encrypting message: {e}")
        return None


def create_protobuf_message(user_id, region):
    try:
        message = like_pb2.like()
        message.uid = int(user_id)
        message.region = region
        return message.SerializeToString()
    except Exception as e:
        app.logger.error(f"Error creating protobuf message: {e}")
        return None


async def send_request(session, encrypted_uid, token, url):
    try:
        edata = bytes.fromhex(encrypted_uid)
        headers = {
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Expect": "100-continue",
            "X-Unity-Version": "2018.4.11f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB55"
        }
        async with session.post(url, data=edata, headers=headers) as response:
            return await response.text()
    except Exception as e:
        app.logger.error(f"Exception in send_request: {e}")
        return None


async def send_multiple_requests(uid, region, url):
    try:
        protobuf_message = create_protobuf_message(uid, region)
        if protobuf_message is None:
            return None
        encrypted_uid = encrypt_message(protobuf_message)
        if encrypted_uid is None:
            return None
        tokens = load_tokens(region)
        if tokens is None:
            return None
        # ✅ Use EVERY token in the file exactly once (none skipped)
        token_list = [t["token"] for t in tokens if isinstance(t, dict) and t.get("token")]
        if not token_list:
            return None
        connector = aiohttp.TCPConnector(limit=100)
        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = [send_request(session, encrypted_uid, tk, url) for tk in token_list]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        return results
    except Exception as e:
        app.logger.error(f"Exception in send_multiple_requests: {e}")
        return None


def create_protobuf(uid):
    try:
        message = uid_generator_pb2.uid_generator()
        message.saturn_ = int(uid)
        message.garena = 1
        return message.SerializeToString()
    except Exception as e:
        app.logger.error(f"Error creating uid protobuf: {e}")
        return None


def enc(uid):
    protobuf_data = create_protobuf(uid)
    if protobuf_data is None:
        return None
    return encrypt_message(protobuf_data)


def make_request(encrypt, region, token):
    try:
        if region == "IND":
            url = "https://client.ind.freefiremobile.com/GetPlayerPersonalShow"
        elif region in {"BR", "US", "SAC", "NA"}:
            url = "https://client.us.freefiremobile.com/GetPlayerPersonalShow"
        else:
            url = "https://clientbp.ppmainecoonghj.com/GetPlayerPersonalShow"
        edata = bytes.fromhex(encrypt)
        headers = {
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Expect": "100-continue",
            "X-Unity-Version": "2018.4.11f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB55"
        }
        response = requests.post(url, data=edata, headers=headers, verify=False)
        binary = response.content
        decoded = visit_count_pb2.Info()
        decoded.ParseFromString(binary)
        return decoded
    except DecodeError as e:
        app.logger.error(f"DecodeError: {e}")
        return None
    except Exception as e:
        app.logger.error(f"Error in make_request: {e}")
        return None


@app.route('/like', methods=['GET'])
def handle_requests():
    global used_count  # ✅ fix added

    if not key_ok(request.args.get("key")):
        return {"error": "Invalid or missing API key"}, 401

    uid = request.args.get("uid")
    region = request.args.get("region", "").upper()
    if not uid or not region:
        return {"error": "UID and region are required"}, 400

    try:
        def process_request():
            global used_count  # ✅ fix added again (for nested function)

            tokens = load_tokens(region)
            if not tokens:
                raise Exception("Failed to load tokens.")
            token = tokens[0]['token']
            encrypted_uid = enc(uid)
            if encrypted_uid is None:
                raise Exception("Encryption of UID failed.")
            before = make_request(encrypted_uid, region, token)
            if before is None:
                raise Exception("Failed to get initial info any problem dm : @arafat_ahmed.")
            before_like = before.AccountInfo.Likes

            if region == "IND":
                url = "https://client.ind.freefiremobile.com/LikeProfile"
            elif region in {"BR", "US", "SAC", "NA"}:
                url = "https://client.us.freefiremobile.com/LikeProfile"
            else:
                url = "https://clientbp.ppmainecoonghj.com/LikeProfile"

            asyncio.run(send_multiple_requests(uid, region, url))

            after = make_request(encrypted_uid, region, token)
            if after is None:
                raise Exception("Failed to get final info.")
            after_like = after.AccountInfo.Likes
            like_given = after_like - before_like
            status = 1 if like_given > 0 else 2

            # ✅ Count only when successful (status == 1)
            if status == 1:
                used_count += 1

            remaining = max(daily_limit - used_count, 0)

            result = OrderedDict([
                ("LikesGivenByAPI", like_given),
                ("LikesafterCommand", after_like),
                ("LikesbeforeCommand", before_like),
                ("PlayerNickname", after.AccountInfo.PlayerNickname),
                ("Level", after.AccountInfo.Levels),
                ("Region", after.AccountInfo.PlayerRegion),
                ("UID", after.AccountInfo.UID),
                ("status", status),
                ("daily_limit", daily_limit),
                ("used", used_count),
                ("remaining", remaining)
            ])

            return app.response_class(
                response=json.dumps(result, separators=(',', ':')),
                status=200,
                mimetype='application/json'
            )

        return process_request()

    except Exception as e:
        app.logger.error(f"Error: {e}")
        return {"error": str(e)}, 500


# 🆕 /remain endpoint
@app.route('/remain', methods=['GET'])
def remain_info():
    global used_count  # ✅ fix added

    remaining = max(daily_limit - used_count, 0)
    data = {
        "daily_limit": daily_limit,
        "remaining": remaining,
        "used": used_count,
        "reset_info": "4:00 AM IST"
    }
    return jsonify(data)


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)
    #join for more update :- @arafat_flex
    #Credit @arafat_flex , @arafat_source , @arafat_ahmed


# ---------------- Web dashboard ----------------
BASE_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f3f5f9;color:#172033;font-family:Arial,sans-serif;direction:rtl}
.wrap{max-width:980px;margin:36px auto;padding:16px}.card{background:white;border:1px solid #e6eaf0;border-radius:18px;padding:22px;box-shadow:0 8px 28px #1720330b}
h1{margin:0 0 8px;font-size:25px}.muted{color:#697386;font-size:14px}.field{margin:16px 0}label{display:block;font-weight:bold;margin-bottom:8px}input,select{width:100%;padding:14px;border:1px solid #d9deea;border-radius:10px;font-size:16px;background:white}
button,.btn{border:0;border-radius:10px;padding:14px 18px;background:#202938;color:white;font-size:16px;font-weight:bold;cursor:pointer;text-decoration:none;display:inline-block}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:20px 0}.stat{background:#f5f7fb;padding:18px;border-radius:13px}.num{font-size:27px;font-weight:bold;margin-top:8px}.alert{padding:12px;border-radius:10px;background:#fff3d8;margin:14px 0}.ok{background:#e5f7ed}.top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
@media(max-width:600px){.stats{grid-template-columns:1fr}.wrap{margin:12px auto}}
"""

LOGIN_PAGE = """<!doctype html><html lang='ar'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>دخول الإدارة</title><style>""" + BASE_STYLE + """</style><body><main class='wrap' style='max-width:460px;margin-top:9vh'><section class='card'><h1>ARAFAT LIKE</h1><p class='muted'>تسجيل دخول لوحة الإدارة</p>{% for m in get_flashed_messages() %}<div class='alert'>{{m}}</div>{% endfor %}<form method='post'><div class='field'><label>اسم المستخدم</label><input name='username' autocomplete='username' required></div><div class='field'><label>كلمة المرور</label><input type='password' name='password' autocomplete='current-password' required></div><button style='width:100%'>تسجيل الدخول</button></form></section></main></body></html>"""

DASHBOARD_PAGE = """<!doctype html><html lang='ar'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>لوحة ARAFAT LIKE</title><style>""" + BASE_STYLE + """</style><body><main class='wrap'><section class='card'><div class='top'><div><h1>ARAFAT LIKE</h1><p class='muted'>لوحة إدارة طلبات Free Fire</p></div><a class='btn' href='/logout'>تسجيل الخروج</a></div>
{% for m in get_flashed_messages() %}<div class='alert'>{{m}}</div>{% endfor %}
{% if not api_configured %}<div class='alert'>تنبيه: متغير API_KEY غير مضبوط في Vercel، لذلك لن تعمل طلبات API حتى تضيفه.</div>{% endif %}
{% if not tokens_ready %}<div class='alert'>تنبيه: ملفات توكنات المناطق غير مكتملة في الحزمة الحالية؛ قد تفشل الطلبات حتى تضيف ملفات التوكن الصحيحة.</div>{% endif %}
<div class='stats'><div class='stat'><div class='muted'>الحد اليومي الحالي</div><div class='num'>{{stats.daily_limit}}</div></div><div class='stat'><div class='muted'>المستخدم</div><div class='num'>{{stats.used}}</div></div><div class='stat'><div class='muted'>المتبقي</div><div class='num'>{{stats.remaining}}</div></div></div>
<h2>إرسال طلب لايك</h2><form method='post' action='/dashboard/like'><div class='field'><label>UID اللاعب</label><input name='uid' inputmode='numeric' pattern='[0-9]+' placeholder='أدخل UID' required></div><div class='field'><label>المنطقة</label><select name='region' required><option value=''>اختر المنطقة</option>{% for r in regions %}<option>{{r}}</option>{% endfor %}</select></div><button type='submit'>تنفيذ الطلب</button></form>
{% if result %}<div class='alert {% if result.status == 1 %}ok{% endif %}'><b>نتيجة آخر طلب</b><pre style='white-space:pre-wrap;direction:ltr;text-align:left'>{{result|tojson(indent=2)}}</pre></div>{% endif %}
<p class='muted'>ملاحظة: عدّاد الاستخدام الحالي محفوظ في ذاكرة التطبيق فقط، وقد يُعاد ضبطه عند إعادة تشغيل Vercel أو بين بيئات التشغيل.</p></section></main></body></html>"""

def dashboard_login_required():
    return bool(session.get("admin_logged_in"))

@app.route('/', methods=['GET'])
def home():
    return redirect(url_for('dashboard') if dashboard_login_required() else url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if not ADMIN_PASSWORD or not app.secret_key:
            flash('إعداد الدخول غير مكتمل: أضف ADMIN_PASSWORD وFLASK_SECRET_KEY في Vercel.')
        elif hmac.compare_digest(username, ADMIN_USERNAME) and hmac.compare_digest(password, ADMIN_PASSWORD):
            session.clear()
            session['admin_logged_in'] = True
            return redirect(url_for('dashboard'))
        else:
            flash('اسم المستخدم أو كلمة المرور غير صحيحة.')
    return render_template_string(LOGIN_PAGE)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET'])
def dashboard():
    if not dashboard_login_required():
        return redirect(url_for('login'))
    remaining = max(daily_limit - used_count, 0)
    stats = {'daily_limit': daily_limit, 'used': used_count, 'remaining': remaining}
    token_files = all(os.path.isfile(name) for name in ('token_ind.json', 'token_br.json', 'token_bd.json'))
    try:
        bd = json.load(open('token_bd.json', encoding='utf-8'))
        token_files = token_files and isinstance(bd, list) and bool(bd)
    except Exception:
        token_files = False
    return render_template_string(DASHBOARD_PAGE, stats=stats, regions=['IND','BR','US','SAC','NA','BD'], result=session.pop('last_result', None), api_configured=bool(API_KEY), tokens_ready=token_files)

@app.route('/dashboard/like', methods=['POST'])
def dashboard_like():
    if not dashboard_login_required():
        return redirect(url_for('login'))
    uid = request.form.get('uid', '').strip()
    region = request.form.get('region', '').strip().upper()
    if not uid.isdigit() or not region:
        flash('أدخل UID رقمياً واختر المنطقة.')
        return redirect(url_for('dashboard'))
    # Call the existing API handler on the server so the API key is never exposed in the browser.
    with app.test_client() as client:
        response = client.get('/like', query_string={'uid': uid, 'region': region, 'key': API_KEY})
        try:
            session['last_result'] = response.get_json() or {'error': response.get_data(as_text=True)}
            session['last_result']['http_status'] = response.status_code
        except Exception:
            session['last_result'] = {'error': 'تعذر قراءة نتيجة الطلب', 'http_status': response.status_code}
    return redirect(url_for('dashboard'))
