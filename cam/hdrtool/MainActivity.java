package com.dsh.hdrtool;

import android.app.Activity;
import android.hardware.Camera;
import android.os.Bundle;
import android.util.Log;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import java.io.File;
import java.io.FileOutputStream;

public class MainActivity extends Activity implements SurfaceHolder.Callback, Camera.PictureCallback {
    static final String TAG = "HDRTool";
    static final String DIR = "/sdcard/Download";
    Camera cam;
    SurfaceView sv;
    int state = 0;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        sv = new SurfaceView(this);
        setContentView(sv);
        sv.getHolder().addCallback(this);
    }

    void out(String name, String s) {
        try {
            File d = new File(DIR); d.mkdirs();
            FileOutputStream f = new FileOutputStream(new File(d, name));
            f.write(s.getBytes("UTF-8")); f.close();
        } catch (Exception e) { Log.e(TAG, "write fail " + name, e); }
    }

    @Override public void surfaceCreated(SurfaceHolder h) {
        try {
            cam = Camera.open(0);
            cam.setPreviewDisplay(h);
            Camera.Parameters p = cam.getParameters();
            out("hdr_before.txt", p.flatten());
            try { p.set("auto-hdr-enable", "disable"); } catch (Throwable t) { out("hdr_apply.txt", "disable fail " + t); }
            try { p.setPictureSize(3264, 2448); } catch (Throwable t) {}
            try { p.setJpegQuality(95); } catch (Throwable t) {}
            try { p.setRotation(90); } catch (Throwable t) {}
            cam.setParameters(p);
            out("hdr_apply.txt", "stage1 disable, auto-hdr=" + safeGet(p, "auto-hdr-enable"));
            cam.startPreview();
            sv.postDelayed(new Runnable() { public void run() { shoot(); } }, 1500);
        } catch (Throwable t) { out("hdr_shot.txt", "init failed " + t); }
    }

    String safeGet(Camera.Parameters p, String k) { try { return p.get(k); } catch (Throwable t) { return "?"; } }

    void shoot() {
        try { cam.takePicture(null, null, MainActivity.this); }
        catch (Throwable t) { out("hdr_shot.txt", "takePicture failed " + t); }
    }

    @Override public void onPictureTaken(byte[] jpeg, Camera c) {
        try {
            File d = new File(DIR); d.mkdirs();
            String name = (state == 0) ? "hdr_off.jpg" : "hdr_on.jpg";
            FileOutputStream f = new FileOutputStream(new File(d, name));
            f.write(jpeg); f.close();
            out("hdr_shot.txt", "saved " + name + " bytes=" + jpeg.length + " (state=" + state + ")");
        } catch (Exception e) { out("hdr_shot.txt", "save failed " + e); }
        if (state == 0) {
            state = 1;
            try {
                Camera.Parameters p = c.getParameters();
                p.set("auto-hdr-enable", "enable");
                try { p.setPictureSize(3264, 2448); } catch (Throwable t) {}
                try { p.setJpegQuality(95); } catch (Throwable t) {}
                try { p.setRotation(90); } catch (Throwable t) {}
                c.setParameters(p);
                out("hdr_apply.txt", "stage2 enable ok, auto-hdr=" + safeGet(p, "auto-hdr-enable"));
                c.startPreview();
                sv.postDelayed(new Runnable() { public void run() { shoot(); } }, 1200);
            } catch (Throwable t) { out("hdr_apply.txt", "stage2 enable failed " + t); release(); }
        } else {
            release();
        }
    }

    void release() { try { cam.stopPreview(); cam.release(); } catch (Throwable t) {} finish(); }

    @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int hh) {}
    @Override public void surfaceDestroyed(SurfaceHolder h) {}
}
