"""SEL NOTEBOOK untuk mengekspor bundle model ke folder models/.

Notebook CKD_NHANES_Pemodelan_XGBoost_HFDE_FINAL_v4.ipynb sudah menyimpan berkas
`xgboost_ckd_APP_FINAL.pkl` pada Bagian 16 (cek keluaran sel penyimpanan). Salin berkas itu apa adanya:

    cp xgboost_ckd_APP_FINAL.pkl models/xgboost_ckd_APP_FINAL.pkl

Server memverifikasi bahwa bundle memuat kunci berikut (lihat app/ml.py, REQUIRED_KEYS):
    pre, selected_cols, xgb, platt_coef, platt_intercept, threshold_screen, all_features, feature_names_out

PENTING: jalankan server dengan versi scikit-learn, xgboost, pandas, dan numpy yang sama dengan
`bundle["versions"]`, karena berkas .pkl peka terhadap versi pustaka. Contoh pengecekan:

    python - <<'EOF'
    import joblib; b = joblib.load("models/xgboost_ckd_APP_FINAL.pkl")
    print(b["versions"]); print(b["threshold_screen"], b["all_features"])
    EOF
"""
