package io.github.skdyoc.singroom;

import com.google.zxing.BinaryBitmap;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.ReaderException;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

final class RoomCode {
    static String parse(String raw) {
        return raw!=null && raw.matches("singroom://join/[0-9]{6}") ? raw.substring(raw.length()-6) : null;
    }

    // 直接读取预览帧的亮度平面，识别失败返回 null，其他类型的二维码返回空串。
    static String read(byte[] data, int width, int height) {
        if (data==null || width<=0 || height<=0 || data.length<width*height) return null;
        PlanarYUVLuminanceSource image = new PlanarYUVLuminanceSource(
            data,width,height,0,0,width,height,false);
        try {
            String text = new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(image))).getText();
            String code = parse(text);
            return code==null ? "" : code;
        } catch (ReaderException | RuntimeException ignored) {
            return null;
        }
    }
}
