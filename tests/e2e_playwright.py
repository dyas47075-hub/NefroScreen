"""Uji end-to-end browser (Playwright) untuk model CKD bawaan. Butuh server berjalan dan dua akun aktif:
    admin / Admin2026 (python -m scripts.create_admin) dan nakes / Nakes2026 (daftar lewat web, lalu disetujui admin)
    uvicorn app.main:app --port 8765
lalu:  python tests/e2e_playwright.py   (butuh: pip install playwright && playwright install chromium)"""
from playwright.sync_api import sync_playwright
U='http://127.0.0.1:8765/'
out=[];errs=[]
ok=lambda n,c:out.append(('OK   ' if c else 'GAGAL ')+n)
def radio(pg,key,val): pg.check(f'input[name="sk-{key}"][value="{val}"]')
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_context(viewport={'width':1280,'height':587}).new_page()
    pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m:errs.append(m.text) if m.type=='error' and 'ERR_NAME' not in m.text and 'fonts' not in m.text.lower() and 'status of 40' not in m.text else None)
    def login(u,pw): pg.fill('#login-username',u); pg.fill('#login-password',pw); pg.click('[data-action=login]'); pg.wait_for_timeout(900)
    pg.goto(U); pg.wait_for_timeout(700)
    ok('halaman login memuat tagline dari konfigurasi', 'penyakit ginjal kronis' in pg.inner_text('#v-login .auth-left h2'))
    ok('login muat satu layar', pg.evaluate('document.documentElement.scrollHeight')<=589)
    login('admin','Admin2026'); ok('admin masuk', pg.evaluate('location.hash')=='#admin')
    ok('menu Kelola Konten sudah tidak ada', pg.locator('a[href="#admin-konten"]').count()==0)
    for r in ['admin-pengguna','admin-model','admin-log']:
        pg.evaluate(f"location.hash='{r}'"); pg.wait_for_timeout(700); ok('halaman '+r, len(pg.inner_text(f'#v-{r} main'))>100)
    t=pg.inner_text('#admin-model-main'); ok('info model dari manifest (13 isian, placeholder)', 'Isian model (13)' in t and 'Placeholder' in t and 'Asam urat' in t)
    pg.click('.view.on [data-action=logout]'); pg.wait_for_timeout(500)
    login('nakes','Nakes2026'); ok('nakes masuk -> dashboard', pg.evaluate('location.hash')=='#dashboard')
    pg.wait_for_timeout(600); ok('bulletin berita sudah dihapus', 'Berita terkini' not in pg.inner_text('#dashboard-main'))
    ok('dashboard memuat tabel skrining terbaru dari ringkasan manifest', 'jenis kelamin' in pg.inner_text('#dashboard-main').lower())
    pg.evaluate("location.hash='skrining'"); pg.wait_for_timeout(700)
    ok('form dibentuk dari manifest (5 kartu)', pg.locator('#skrining-main .chead').count()==5 and 'Asam urat' in pg.inner_text('#skrining-main'))
    pg.click('[data-action=submit-screening]'); ok('validasi form kosong', pg.locator('#v-skrining .err').count()>3)
    pg.fill('#sk-usia','67'); radio(pg,'jenis_kelamin','Laki-laki'); pg.fill('#sk-berat_kg','78'); pg.fill('#sk-tinggi_cm','169'); pg.fill('#sk-sistolik','148'); pg.fill('#sk-diastolik','92');
    ok('BMI otomatis 27,3', pg.input_value('#sk-bmi')=='27,3')
    ok('insulin terkunci sebelum diabetes=Ya', pg.is_disabled('input[name="sk-insulin"][value="Ya"]'))
    radio(pg,'diabetes','Ya'); ok('insulin aktif saat diabetes=Ya', not pg.is_disabled('input[name="sk-insulin"][value="Ya"]'))
    radio(pg,'insulin','Tidak'); radio(pg,'obat_oral','Ya'); radio(pg,'pernah_merokok','Tidak')
    ok('kemajuan terisi penuh', pg.inner_text('#sk-prog').split(' dari ')[0]==pg.inner_text('#sk-prog').split(' dari ')[1])
    pg.fill('#sk-diastolik','149'); pg.click('[data-action=submit-screening]'); pg.wait_for_timeout(300); ok('aturan diastolik < sistolik ditegakkan', 'diastolik' in pg.inner_text('#sk-err').lower())
    pg.fill('#sk-diastolik','92'); pg.click('[data-action=submit-screening]'); pg.wait_for_timeout(1300)
    ok('hasil tampil dari server', pg.evaluate('location.hash')=='#hasil' and 'Risiko' in pg.inner_text('#hasil-main') and '67 tahun' in pg.inner_text('#hasil-main'))
    ok('SHAP dan saran tampil', 'Menaikkan' in pg.inner_text('#hasil-main') and 'kreatinin' in pg.inner_text('#hasil-main'))
    pg.evaluate("location.hash='riwayat'"); pg.wait_for_timeout(900); ok('riwayat dengan kolom manifest', 'asam urat' in pg.inner_text('#riwayat-main').lower() and 'PSN-' in pg.inner_text('#rw-body'))
    pg.click('.view.on .u-name'); pg.wait_for_timeout(500); pg.fill('#pf-faskes','Klinik Baru'); pg.click('[data-action=profil-save]'); pg.wait_for_timeout(800); ok('edit profil', 'diperbarui' in pg.inner_text('#toast'))
    pg.evaluate("location.hash='admin'"); pg.wait_for_timeout(500); ok('nakes tak bisa buka admin', pg.evaluate('location.hash')=='#dashboard')
    pg.reload(); pg.wait_for_timeout(1000); ok('sesi bertahan setelah reload', pg.evaluate('location.hash')=='#dashboard' and pg.is_visible('#v-dashboard'))
    b.close()
print('\n'.join(out)); print('galat konsol/halaman:',errs)
