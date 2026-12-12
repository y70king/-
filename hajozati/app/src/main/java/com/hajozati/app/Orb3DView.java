package com.hajozati.app;

import android.content.Context;
import android.graphics.Camera;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.Shader;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;

/**
 * A slowly spinning 3D medallion (thick gold-rimmed coin) showing the specialty icon on the front
 * and a medical cross on the back. Drag it sideways to spin it.
 */
public class Orb3DView extends View {
    private final Camera camera = new Camera();
    private final Matrix matrix = new Matrix();
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint textPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private String icon = "⚕️";

    private float angle = 20f;
    private float velocity = 35f;
    private static final float BASE_SPEED = 35f;
    private long lastFrame;
    private boolean dragging;
    private float lastX;
    private long lastMoveTime;

    public Orb3DView(Context c) {
        super(c);
        textPaint.setTextAlign(Paint.Align.CENTER);
        camera.setLocation(0, 0, -14);
    }

    public void setIcon(String s) { icon = s; invalidate(); }

    /** Stops the animation clock (used for static screenshots). */
    public void setAngle(float a) { angle = a; velocity = 0; }

    @Override
    protected void onDraw(Canvas c) {
        long now = SystemClock.uptimeMillis();
        float dt = lastFrame == 0 ? 0 : Math.min(0.05f, (now - lastFrame) / 1000f);
        lastFrame = now;
        if (!dragging) {
            angle += velocity * dt;
            if (velocity != 0) velocity += (BASE_SPEED - velocity) * Math.min(1f, dt * 1.2f);
        }

        float w = getWidth(), h = getHeight();
        float cx = w / 2f, cy = h / 2f - h * 0.04f;
        float r = Math.min(w, h) * 0.36f;
        float a = ((angle % 360) + 360) % 360;
        double rad = Math.toRadians(a);
        float cos = (float) Math.cos(rad);
        float tiltX = (float) Math.sin(now / 1500.0) * 10f;

        // Soft floor shadow that narrows as the coin turns edge-on.
        float sw = r * (0.45f + 0.55f * Math.abs(cos));
        float sy = cy + r + h * 0.08f;
        paint.setShader(new RadialGradient(cx, sy, Math.max(1f, sw), 0x3812434F, 0x0012434F, Shader.TileMode.CLAMP));
        c.save();
        c.scale(1f, 0.22f, cx, sy);
        c.drawCircle(cx, sy, sw, paint);
        c.restore();
        paint.setShader(null);

        // Halo
        paint.setShader(new RadialGradient(cx, cy, r * 1.45f, 0x335FC9B0, 0x005FC9B0, Shader.TileMode.CLAMP));
        c.drawCircle(cx, cy, r * 1.45f, paint);
        paint.setShader(null);

        boolean front = cos >= 0;
        float faceAngle = front ? a : a + 180f;
        float thick = r * 0.28f;
        float step = Math.max(1f, thick / 18f);
        float light = 0.55f + 0.45f * Math.abs((float) Math.sin(rad));
        for (float z = thick / 2; z > -thick / 2; z -= step) {
            float t = (thick / 2 - z) / thick; // 0 back .. 1 front
            int col = blend(0xFF8FA9B3, 0xFFE6EEF2, t * 0.85f);
            paint.setColor(shade(col, light));
            begin(c, faceAngle, tiltX, z, cx, cy);
            c.drawCircle(cx, cy, r, paint);
            c.restore();
        }

        begin(c, faceAngle, tiltX, -thick / 2, cx, cy);
        paint.setShader(new RadialGradient(cx - r * 0.35f, cy - r * 0.4f, r * 1.6f,
                new int[]{0xFFC4F3EF, 0xFF22B3AD, 0xFF0A6F6B}, new float[]{0f, 0.45f, 1f}, Shader.TileMode.CLAMP));
        c.drawCircle(cx, cy, r, paint);
        paint.setShader(null);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(r * 0.06f);
        paint.setColor(0xFFFFFFFF);
        c.drawCircle(cx, cy, r * 0.9f, paint);
        paint.setStrokeWidth(r * 0.02f);
        paint.setColor(0x88FFFFFF);
        c.drawCircle(cx, cy, r * 0.82f, paint);
        paint.setStyle(Paint.Style.FILL);
        if (front) {
            textPaint.setTextSize(r * 0.95f);
            textPaint.setColor(Color.WHITE);
            c.drawText(icon, cx, cy + r * 0.33f, textPaint);
        } else {
            textPaint.setTextSize(r * 1.05f);
            textPaint.setColor(0xFFFFFFFF);
            textPaint.setShadowLayer(r * 0.05f, 0, r * 0.03f, 0x66000000);
            c.drawText("✚", cx, cy + r * 0.36f, textPaint);
            textPaint.clearShadowLayer();
        }
        // Glossy reflection
        paint.setShader(new RadialGradient(cx - r * 0.3f, cy - r * 0.45f, r * 0.7f,
                0x55FFFFFF, 0x00FFFFFF, Shader.TileMode.CLAMP));
        c.drawCircle(cx, cy, r, paint);
        paint.setShader(null);
        c.restore();

        if (velocity != 0 || dragging) postInvalidateOnAnimation();
    }

    private void begin(Canvas c, float ry, float rx, float z, float cx, float cy) {
        camera.save();
        camera.rotateX(rx);
        camera.rotateY(ry);
        camera.translate(0, 0, z);
        camera.getMatrix(matrix);
        camera.restore();
        matrix.preTranslate(-cx, -cy);
        matrix.postTranslate(cx, cy);
        c.save();
        c.concat(matrix);
    }

    private static int blend(int a, int b, float t) {
        int r = (int) (Color.red(a) + (Color.red(b) - Color.red(a)) * t);
        int g = (int) (Color.green(a) + (Color.green(b) - Color.green(a)) * t);
        int bl = (int) (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * t);
        return Color.rgb(r, g, bl);
    }

    private static int shade(int c, float f) {
        return Color.rgb((int) (Color.red(c) * f), (int) (Color.green(c) * f), (int) (Color.blue(c) * f));
    }

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                dragging = true;
                lastX = e.getX();
                lastMoveTime = SystemClock.uptimeMillis();
                if (getParent() != null) getParent().requestDisallowInterceptTouchEvent(true);
                invalidate();
                return true;
            case MotionEvent.ACTION_MOVE: {
                float dx = e.getX() - lastX;
                long now = SystemClock.uptimeMillis();
                float dts = Math.max(0.008f, (now - lastMoveTime) / 1000f);
                angle += dx * 0.8f;
                velocity = Math.max(-900f, Math.min(900f, dx * 0.8f / dts));
                lastX = e.getX();
                lastMoveTime = now;
                invalidate();
                return true;
            }
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                dragging = false;
                if (velocity == 0) velocity = BASE_SPEED;
                lastFrame = 0;
                performClick();
                invalidate();
                return true;
            default:
                return super.onTouchEvent(e);
        }
    }

    @Override
    public boolean performClick() { return super.performClick(); }
}
