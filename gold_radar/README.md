# رادار الذهب

- `radar.py`: الفحص الكامل. يجيب البيانات، يفحص القواعد، يتابع الصفقات، ويكتب `dashboard/data.json` و`state.json`.
- `watch.sh`: يشغّل `radar.py` أول ما تسكّر كل شمعة ربع ساعة. `next.sh` ينتظر النتيجة الجاية ويطبعها، ويشغّل المراقب إذا واگف.
- شموع الذهب: TradingView (OANDA) مباشر عن طريق `tv_bars.js`، وأوقاتها من مطابقة Dukascopy، وYahoo آخر احتياطي.
- شراء ضد الاتجاه: تجربة على الورق بس (`trial` بـ `radar.py`)، بدون إشعار دخول. خسر بالاختبار (`against` بـ `backtest.json`).
- الخطط اللي مستواها خارج المدى المتوقع لـ12 ساعة تنعرض مطوية كـ "بعيدة".
- `setups.py`: قواعد الدخول والخروج. نفس الكود يستعمله الاختبار والمراقبة.
- `factors.py` و`sources.py`: المؤشرات والمصادر (Yahoo، وDukascopy احتياطي إذا وگف، Swissquote، CFTC، Forex Factory، Google News).
- `backtest.py`: اختبار 10 سنين (`backtest.json`). `replay.py`: إعادة أيام سابقة على كود المراقبة نفسه.
- `dashboard/index.html`: اللوحة. `notes.json`: ملخص الأخبار بالعربي، ينكتب باليد.

تحليل تعليمي مو توصية.
