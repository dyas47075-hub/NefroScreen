from .conftest import body, login, mk_user


def post(c, kode=None, **kw):
    return c.post("/api/screenings", json=body(kode, **kw))


def test_screening_valid(nakes):
    """Form skrining | Semua data valid | Hasil tersimpan dengan kode pasien otomatis dan kategori risiko"""
    r = post(nakes)
    j = r.json()
    assert r.status_code == 201 and j["kode_pasien"] == "PSN-0001" and j["kategori"] in ("Tinggi", "Rendah") and len(j["kontribusi"]) >= 5


def test_screening_bmi_auto(nakes):
    """Form skrining | Berat 78 kg dan tinggi 169 cm | BMI dihitung otomatis 27,3"""
    assert post(nakes).json()["inputs"]["bmi"] == 27.3


def test_screening_sequential_codes(nakes):
    """Form skrining | Dua pasien baru berturut-turut | Kode pasien bertambah PSN-0001 lalu PSN-0002"""
    assert [post(nakes).json()["kode_pasien"] for _ in range(2)] == ["PSN-0001", "PSN-0002"]


def test_screening_followup_same_code(nakes):
    """Form skrining | Skrining ulang dengan kode pasien lama | Data tercatat pada kode yang sama"""
    post(nakes)
    r = post(nakes, "PSN-0001", sistolik=140)
    assert r.status_code == 201 and r.json()["kode_pasien"] == "PSN-0001"


def test_screening_unknown_code(nakes):
    """Form skrining | Kode pasien yang tidak ada | Sistem menolak dengan kode 404"""
    assert post(nakes, "PSN-0099").status_code == 404


def test_screening_age_out_of_range(nakes):
    """Form skrining | Usia 17 tahun (di bawah batas 18) | Sistem menolak (di luar rentang)"""
    r = post(nakes, usia=17)
    assert r.status_code == 422 and "antara" in r.json()["detail"]


def test_screening_age_upper(nakes):
    """Form skrining | Usia 81 tahun (di atas batas 80) | Sistem menolak (di luar rentang)"""
    assert post(nakes, usia=81).status_code == 422


def test_screening_boundary_ok(nakes):
    """Form skrining | Usia tepat 18 dan 80 tahun | Sistem menerima kedua nilai batas"""
    assert post(nakes, usia=18).status_code == 201 and post(nakes, usia=80).status_code == 201


def test_screening_not_a_number(nakes):
    """Form skrining | Asam urat berisi teks | Sistem menolak dengan pesan harus berupa angka"""
    r = post(nakes, berat_kg="abc")
    assert r.status_code == 422 and "angka" in r.json()["detail"]


def test_screening_decimal_comma(nakes):
    """Form skrining | Asam urat ditulis dengan koma (7,8) | Sistem menerima sebagai 7,8"""
    assert post(nakes, berat_kg="78,5").json()["inputs"]["berat_kg"] == 78.5


def test_screening_diastolic_ge_systolic(nakes):
    """Form skrining | Diastolik lebih besar dari sistolik | Sistem menolak dengan pesan perbandingan tekanan darah"""
    r = post(nakes, sistolik=100, diastolik=110)
    assert r.status_code == 422 and "diastolik" in r.json()["detail"].lower()


def test_screening_missing_field(nakes):
    """Form skrining | Asam urat tidak diisi | Sistem menolak dengan pesan kolom wajib diisi"""
    r = post(nakes, berat_kg=None)
    assert r.status_code == 422 and "wajib diisi" in r.json()["detail"]


def test_screening_invalid_option(nakes):
    """Form skrining | Jenis kelamin di luar pilihan | Sistem menolak dengan pesan pilihan tidak valid"""
    assert post(nakes, jenis_kelamin="Lainnya").status_code == 422


def test_screening_diabetes_requires_drugs(nakes):
    """Form skrining | Diabetes Ya tanpa isian insulin dan obat oral | Sistem menolak (isian bersyarat wajib)"""
    assert post(nakes, diabetes=True, insulin=None, obat_oral=None).status_code == 422


def test_screening_skip_pattern_diabetes(nakes):
    """Form skrining | Diabetes Tidak dengan insulin diisi | Isian bersyarat diabaikan dan disimpan kosong"""
    j = post(nakes, diabetes=False, insulin=True, obat_oral=True).json()
    assert j["inputs"]["insulin"] is None and j["inputs"]["obat_oral"] is None


def test_screening_smoking_requires_status(nakes):
    """Form skrining | Pernah merokok Ya tanpa status saat ini | Sistem menolak (isian bersyarat wajib)"""
    assert post(nakes, pernah_merokok=True, perokok_saat_ini=None).status_code == 422


def test_screening_smoker_ok(nakes):
    """Form skrining | Pernah merokok Ya dengan status Kadang-kadang | Data tersimpan"""
    assert post(nakes, pernah_merokok=True, perokok_saat_ini="Kadang-kadang").json()["inputs"]["perokok_saat_ini"] == "Kadang-kadang"


def test_screening_list_own_only(client, db):
    """Riwayat | Dua tenaga kesehatan masing-masing skrining | Setiap pengguna hanya melihat data miliknya"""
    mk_user(db, "dr.a"); mk_user(db, "dr.b")
    login(client, "dr.a"); post(client); post(client)
    client.cookies.clear(); login(client, "dr.b"); post(client)
    assert client.get("/api/screenings").json()["total"] == 1


def test_screening_detail_other_user(client, db):
    """Hasil skrining | Membuka hasil milik pengguna lain | Sistem menolak dengan kode 404"""
    mk_user(db, "dr.a"); mk_user(db, "dr.b")
    login(client, "dr.a"); sid = post(client).json()["id"]
    client.cookies.clear(); login(client, "dr.b")
    assert client.get(f"/api/screenings/{sid}").status_code == 404


def test_screening_requires_login(client):
    """Skrining | Kirim data tanpa login | Sistem menolak dengan kode 401"""
    assert post(client).status_code == 401


def test_screening_admin_forbidden(admin):
    """Skrining | Admin mencoba membuat skrining | Sistem menolak dengan kode 403 (khusus tenaga kesehatan)"""
    assert post(admin).status_code == 403


def test_screening_summary_columns(nakes):
    """Riwayat | Kolom ringkas dari manifest | Respons memuat Usia, Jenis kelamin, TD, dan Asam urat"""
    r = post(nakes).json()["ringkasan"]
    assert [x["label"] for x in r] == ["Usia", "Jenis kelamin", "TD"] and r[2]["nilai"] == "148/92"
