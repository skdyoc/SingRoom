package io.github.skdyoc.singroom;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.ImageFormat;
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
import android.hardware.Camera;
import android.os.Bundle;
import android.view.Gravity;
import android.view.TextureView;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.TextView;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@SuppressWarnings("deprecation")
public final class RoomScanner extends Activity implements TextureView.SurfaceTextureListener {
    private final ExecutorService decoder = Executors.newSingleThreadExecutor();
    private TextureView preview;
    private TextView prompt;
    private Camera camera;
    private boolean active;
    private int width, height, angle;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout layout = new FrameLayout(this);
        layout.setFitsSystemWindows(true);
        layout.setBackgroundColor(Color.BLACK);
        preview = new TextureView(this);
        preview.setSurfaceTextureListener(this);
        layout.addView(preview);
        prompt = new TextView(this);
        prompt.setText("请对准同唱大屏的房间二维码");
        prompt.setTextColor(Color.WHITE);
        prompt.setTextSize(17);
        prompt.setGravity(Gravity.CENTER);
        prompt.setPadding(24,44,24,44);
        prompt.setBackgroundColor(0xb0000000);
        layout.addView(prompt, new FrameLayout.LayoutParams(-1,-2,Gravity.TOP));
        Button cancel = new Button(this);
        cancel.setText("取消扫码");
        cancel.setOnClickListener(v -> finish());
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(-2,-2,Gravity.CENTER_HORIZONTAL|Gravity.BOTTOM);
        params.bottomMargin = (int)(36*getResources().getDisplayMetrics().density);
        layout.addView(cancel,params);
        setContentView(layout);
        if (!allowed()) requestPermissions(new String[]{Manifest.permission.CAMERA},1);
    }

    private boolean allowed() {
        return checkSelfPermission(Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED;
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request,permissions,results);
        if (allowed()) start();
        else fail("请在系统设置中允许同唱使用相机，或输入六位房间号");
    }

    private void fail(String message) {
        setResult(RESULT_FIRST_USER,new Intent().putExtra("error",message));
        finish();
    }

    private void start() {
        if (!active || !preview.isAvailable() || camera!=null || isFinishing() || !allowed()) return;
        try {
            Camera.CameraInfo info = new Camera.CameraInfo();
            int id=0;
            while (id<Camera.getNumberOfCameras()) {
                Camera.getCameraInfo(id,info);
                if (info.facing==Camera.CameraInfo.CAMERA_FACING_BACK) break;
                id++;
            }
            if (id==Camera.getNumberOfCameras()) { fail("没有后置相机，请输入六位房间号"); return; }
            camera = Camera.open(id);
            Camera.Parameters params = camera.getParameters();
            Camera.Size best = params.getSupportedPreviewSizes().stream()
                .min(java.util.Comparator.comparingInt(s -> Math.abs(s.width*s.height-1280*720))).get();
            width=best.width;
            height=best.height;
            params.setPreviewSize(width,height);
            params.setPreviewFormat(ImageFormat.NV21);
            if (params.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE))
                params.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
            camera.setParameters(params);
            angle = (info.orientation+360-90*getWindowManager().getDefaultDisplay().getRotation())%360;
            camera.setDisplayOrientation(angle);
            fit();
            camera.setPreviewTexture(preview.getSurfaceTexture());
            camera.startPreview();
            next();
        } catch (RuntimeException | IOException e) {
            fail("相机不可用，请输入六位房间号");
        }
    }

    private void fit() {
        if (camera==null) return;
        float x=preview.getWidth(), y=preview.getHeight();
        float ratio=angle%180==0 ? (float)width/height : (float)height/width;
        Matrix scale = new Matrix();
        scale.setScale(Math.max(1,ratio*y/x), Math.max(1,x/y/ratio), x/2, y/2);
        preview.setTransform(scale);
    }

    private void next() {
        if (camera==null || isFinishing()) return;
        camera.setOneShotPreviewCallback((bytes, source) -> {
            if (camera!=source || isFinishing()) return;
            final int w=width,h=height;
            decoder.execute(() -> {
                String code=RoomCode.read(bytes,w,h);
                runOnUiThread(() -> {
                    if (camera!=source || isFinishing()) return;
                    if (code!=null && !code.isEmpty()) {
                        setResult(RESULT_OK,new Intent().putExtra("code",code));
                        finish();
                        return;
                    }
                    if (code!=null) prompt.setText("不是同唱房间码，请对准大屏右上角");
                    preview.postDelayed(this::next,140);
                });
            });
        });
    }

    private void release() {
        if (camera!=null) {
            camera.release();
            camera=null;
        }
    }

    @Override protected void onResume() { super.onResume(); active=true; start(); }
    @Override protected void onPause() { active=false; release(); super.onPause(); }
    @Override protected void onDestroy() { decoder.shutdownNow(); super.onDestroy(); }
    @Override public void onSurfaceTextureAvailable(SurfaceTexture t,int w,int h) { start(); }
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture t,int w,int h) { fit(); }
    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture t) { release(); return true; }
    @Override public void onSurfaceTextureUpdated(SurfaceTexture t) {}
}
