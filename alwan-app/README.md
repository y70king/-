# تطبيق مطبعة الوان (أندرويد)

تسجيل أعمال الزبائن وإرسال تفاصيلها عبر واتساب أو واتساب الأعمال. البيانات محفوظة في الهاتف فقط.

- الواجهة والمنطق: `app/src/main/assets/index.html`
- الربط مع أندرويد (الحفظ، واتساب، جهات الاتصال، النسخ الاحتياطي): `MainActivity.java`

## البناء

```sh
export ANDROID_HOME=/path/to/sdk            # platforms;android-34, build-tools;34.0.0
export ALWAN_KEYSTORE=/path/alwan-key.jks ALWAN_KEY_PASS=...
gradle testReleaseUnitTest assembleRelease
```

مفتاح التوقيع غير موجود في المستودع. كل تحديث يجب أن يوقَّع بالمفتاح نفسه، وارفع `versionCode` مع كل إصدار.
