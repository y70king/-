package com.hajozati.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.os.Bundle;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;

/** Edit the fixed replies (welcome, booking keyword, confirmation...) and extra booking questions. */
public class MessagesActivity extends Activity {

    private EditText welcome, keywords, askName, confirm, cancelKw, cancelMsg;
    private Switch groups;
    private List<Prefs.Question> questions;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        setTitle("الرسائل والأسئلة");
        questions = Prefs.questions(this);
        welcome = Ui.input(this, "رسالة الترحيب", Prefs.welcome(this), true);
        keywords = Ui.input(this, "حجز", Prefs.keywords(this), false);
        askName = Ui.input(this, "", Prefs.askName(this), true);
        confirm = Ui.input(this, "", Prefs.confirm(this), true);
        cancelKw = Ui.input(this, "الغاء", Prefs.cancelKw(this), false);
        cancelMsg = Ui.input(this, "", Prefs.cancelMsg(this), true);
        render();
    }

    private void render() {
        LinearLayout root = Ui.page(this);

        LinearLayout help = Ui.card(this);
        help.setBackground(Ui.round(this, Ui.PRIMARY_LIGHT, 14, 0));
        help.addView(Ui.text(this, "متغيرات يمكنك استخدامها داخل الرسائل:", 14, Ui.TEXT, true));
        help.addView(Ui.text(this, "{name} اسم المريض   {number} رقم الدور\n{doctor} اسم الطبيب   {specialty} الاختصاص\n{date} تاريخ اليوم   {اسم الخانة} جواب أي سؤال إضافي",
                13, Ui.TEXT, false));
        root.addView(help);

        LinearLayout c1 = Ui.card(this);
        c1.addView(Ui.title(this, "👋 رسالة الترحيب"));
        c1.addView(Ui.muted(this, "تُرسل مرة واحدة فقط لكل محادثة في اليوم، وتعود في اليوم التالي."));
        detach(welcome); c1.addView(welcome);
        root.addView(c1);

        LinearLayout c2 = Ui.card(this);
        c2.addView(Ui.title(this, "📅 طلب الحجز"));
        c2.addView(Ui.muted(this, "كلمة طلب الحجز (يمكن أكثر من كلمة، افصل بينها بفاصلة):"));
        detach(keywords); c2.addView(keywords);
        c2.addView(Ui.muted(this, "إذا كتب المريض كلمة الحجز بدون اسم، يُسأل:"));
        detach(askName); c2.addView(askName);
        c2.addView(Ui.muted(this, "رسالة تأكيد الحجز:"));
        detach(confirm); c2.addView(confirm);
        root.addView(c2);

        LinearLayout c3 = Ui.card(this);
        c3.addView(Ui.title(this, "❓ أسئلة وخانات إضافية للحجز"));
        c3.addView(Ui.muted(this, "تُسأل بالترتيب بعد اسم المريض، وتُحفظ الأجوبة مع الحجز (مثل: العمر، رقم الهاتف، سبب الزيارة، الوقت المناسب)."));
        c3.addView(Ui.space(this, 6));
        if (questions.isEmpty()) c3.addView(Ui.muted(this, "لا توجد أسئلة إضافية."));
        for (int i = 0; i < questions.size(); i++) {
            final int idx = i;
            Prefs.Question q = questions.get(i);
            LinearLayout row = Ui.vbox(this);
            int p = Ui.dp(this, 10);
            row.setPadding(p, p, p, p);
            row.setBackground(Ui.round(this, Color.parseColor("#F8FAFC"), 10, Color.parseColor("#E2E8F0")));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
            lp.bottomMargin = Ui.dp(this, 8);
            row.setLayoutParams(lp);
            row.addView(Ui.text(this, (i + 1) + ". " + q.label, 15, Ui.TEXT, true));
            row.addView(Ui.muted(this, q.question));
            row.setOnClickListener(v -> new AlertDialog.Builder(this)
                    .setTitle(q.label)
                    .setItems(new String[]{"تعديل", "تحريك للأعلى", "حذف"}, (d, which) -> {
                        if (which == 0) editQuestion(idx);
                        else if (which == 1 && idx > 0) {
                            questions.add(idx - 1, questions.remove(idx));
                            render();
                        } else if (which == 2) {
                            questions.remove(idx);
                            render();
                        }
                    }).show());
            c3.addView(row);
        }
        c3.addView(Ui.outline(this, "➕ إضافة سؤال / خانة", v -> editQuestion(-1)));
        root.addView(c3);

        LinearLayout c4 = Ui.card(this);
        c4.addView(Ui.title(this, "✖️ إلغاء الطلب"));
        c4.addView(Ui.muted(this, "كلمة الإلغاء أثناء الحجز:"));
        detach(cancelKw); c4.addView(cancelKw);
        c4.addView(Ui.muted(this, "رسالة الإلغاء:"));
        detach(cancelMsg); c4.addView(cancelMsg);
        if (groups == null) {
            groups = new Switch(this);
            groups.setText("الرد أيضاً في مجموعات الواتساب");
            groups.setTextColor(Ui.TEXT);
            groups.setTextSize(15);
            groups.setChecked(Prefs.replyGroups(this));
        }
        detach(groups); c4.addView(groups);
        root.addView(c4);

        root.addView(Ui.primary(this, "💾 حفظ", v -> save()));
        root.addView(Ui.outline(this, "↺ استرجاع الرسائل الافتراضية", v -> new AlertDialog.Builder(this)
                .setMessage("استرجاع النصوص الافتراضية؟ (الأسئلة الإضافية تبقى كما هي)")
                .setPositiveButton("نعم", (d, w) -> {
                    welcome.setText(Prefs.DEF_WELCOME);
                    keywords.setText(Prefs.DEF_KEYWORDS);
                    askName.setText(Prefs.DEF_ASK_NAME);
                    confirm.setText(Prefs.DEF_CONFIRM);
                    cancelKw.setText(Prefs.DEF_CANCEL_KW);
                    cancelMsg.setText(Prefs.DEF_CANCEL_MSG);
                })
                .setNegativeButton("لا", null).show()));
    }

    private static void detach(android.view.View v) {
        if (v.getParent() instanceof android.view.ViewGroup) ((android.view.ViewGroup) v.getParent()).removeView(v);
    }

    private void editQuestion(int idx) {
        LinearLayout box = Ui.vbox(this);
        int p = Ui.dp(this, 16);
        box.setPadding(p, p, p, 0);
        Prefs.Question q = idx >= 0 ? questions.get(idx) : null;
        TextView l1 = Ui.muted(this, "اسم الخانة (مثال: العمر):");
        EditText label = Ui.input(this, "العمر", q == null ? "" : q.label, false);
        TextView l2 = Ui.muted(this, "نص السؤال الذي يُرسل للمريض:");
        EditText question = Ui.input(this, "كم عمر المريض؟", q == null ? "" : q.question, true);
        box.addView(l1); box.addView(label); box.addView(l2); box.addView(question);
        new AlertDialog.Builder(this)
                .setTitle(idx >= 0 ? "تعديل السؤال" : "سؤال جديد")
                .setView(box)
                .setPositiveButton("حفظ", (d, w) -> {
                    String lb = label.getText().toString().trim();
                    String qt = question.getText().toString().trim();
                    if (lb.isEmpty() || qt.isEmpty()) { toast("املأ الحقلين"); return; }
                    if (idx >= 0) { questions.get(idx).label = lb; questions.get(idx).question = qt; }
                    else questions.add(new Prefs.Question(lb, qt));
                    render();
                })
                .setNegativeButton("إلغاء", null)
                .show();
    }

    private void save() {
        if (keywords.getText().toString().trim().isEmpty()) { toast("كلمة الحجز مطلوبة"); return; }
        Prefs.sp(this).edit()
                .putString("welcome", welcome.getText().toString())
                .putString("keywords", keywords.getText().toString().trim())
                .putString("ask_name", askName.getText().toString())
                .putString("confirm", confirm.getText().toString())
                .putString("cancel_kw", cancelKw.getText().toString().trim())
                .putString("cancel_msg", cancelMsg.getText().toString())
                .putBoolean("groups", groups.isChecked())
                .apply();
        Prefs.saveQuestions(this, questions);
        toast("تم الحفظ ✓");
        finish();
    }

    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }
}
