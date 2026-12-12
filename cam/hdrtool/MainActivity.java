package com.dsh.hdrtool;

import android.app.Activity;
import android.hardware.Camera;
import android.os.Bundle;
import android.util.Log;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import java.io.File;
import java.io.FileOutputStream;
import java.io.PrintWriter;

public class MainActivity extends Activity implements SurfaceHolder.Callback, Camera.PictureCallback {
    static final String TAG = "HDRTool";
    static final String DIR = "/sdcard/Download";
    Camera cam;
    SurfaceView sv;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        sv = new SurfaceView(this);
        setContentView(sv);
        sv.getHolder().addCallback(this);
    }

    void out(String name, String s) {
        try {
            File d = new File(DIR);
            d.mkdirs();
            FileOutputStream f = new FileOutputStream(new File(d, name));
            f.write(s.getBytes("UTF-8"));
            f.close();
        } catch (Exception e) { Log.e(TAG, "write fail " + name, e); }
    }

    @Override public void surfaceCreated(SurfaceHolder h) {
        try {
            cam = Camera.open(0);
            cam.setPreviewDisplay(h);
            Camera.Parameters p = cam.getParameters();
            out("hdr_before.txt", p.flatten());
            String set = "none", scene = "none";
            try { p.set("auto-hdr-enable", "enable"); set = "ok"; }
            catch (Throwable t) { set = "fail:" + t.getClass().getSimpleName(); }
            try { p.set("hdr-need-1x", "false"); } catch (Throwable t) {}
            try { p.setPictureSize(3264, 2448); } catch (Throwable t) {}
            try { p.setJpegQuality(95); } catch (Throwable t) {}
            try { cam.setParameters(p); out("hdr_apply.txt", "setParameters ok, auto-hdr=" + set); }
            catch (Throwable t) {
                out("hdr_apply.txt", "setParameters threw " + t + "\nstep=" + set);
                try {
                    Camera.Parameters q = cam.getParameters();
                    q.set("scene-mode", "hdr");
                    cam.setParameters(q);
                    out("hdr_apply.txt", "fallback scene-mode=hdr ok");
                } catch (Throwable t2) {
                    out("hdr_apply.txt", "fallback scene-mode=hdr failed " + t2);
                }
            }
            out("hdr_after.txt", cam.getParameters().flatten());
            cam.startPreview();
            sv.postDelayed(new Runnable() { public void run() {
                try { cam.takePicture(null, null, MainActivity.this); }
                catch (Throwable t) { out("hdr_shot.txt", "takePicture failed " + t); }
            }}, 1500);
        } catch (Throwable t) {
            out("hdr_shot.txt", "open/init failed " + t);
        }
    }

    @Override public void onPictureTaken(byte[] jpeg, Camera c) {
        try {
            File d = new File(DIR); d.mkdirs();
            FileOutputStream f = new FileOutputStream(new File(d, "hdr_hal_test.jpg"));
            f.write(jpeg); f.close();
            out("hdr_shot.txt", "saved hdr_hal_test.jpg bytes=" + jpeg.length);
        } catch (Exception e) { out("hdr_shot.txt", "save failed " + e); }
        try { c.stopPreview(); c.release(); } catch (Throwable t) {}
        finish();
    }

    @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int hh) {}
    @Override public void surfaceDestroyed(SurfaceHolder h) {
        try { if (cam != null) { cam.stopPreview(); cam.release(); } } catch (Throwable t) {}
    }
}
