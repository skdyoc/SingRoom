package io.github.skdyoc.singroom;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.qrcode.QRCodeWriter;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

public final class RoomCodeSmoke {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("扫码结果不符合预期");
    }

    private static String decode(String text) throws Exception {
        BitMatrix qr=new QRCodeWriter().encode(text,BarcodeFormat.QR_CODE,240,240);
        byte[] frame=new byte[240*240];
        for(int y=0;y<240;y++) for(int x=0;x<240;x++) frame[y*240+x]=(byte)(qr.get(x,y)?0:255);
        return RoomCode.read(frame,240,240);
    }

    public static void main(String[] args) throws Exception {
        check("001234".equals(decode("singroom://join/001234")));
        for (String text:new String[]{"https://example.org/","singroom://join/1234567",
                                       "singroom://join/123456?next=0","singroom://join/abc123"})
            check("".equals(decode(text)));
        check(RoomCode.read(new byte[640*480],640,480)==null);
        for(int i=0;i<args.length;i+=2) {
            BufferedImage image=ImageIO.read(new File(args[i]));
            int w=image.getWidth(),h=image.getHeight();
            byte[] frame=new byte[w*h],turned=new byte[w*h];
            for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
                int rgb=image.getRGB(x,y);
                int lum=((rgb>>16&255)+2*(rgb>>8&255)+(rgb&255))/4;
                turned[x*h+h-y-1]=frame[y*w+x]=(byte)lum;
            }
            check(args[i+1].equals(RoomCode.read(frame,w,h)));
            check(args[i+1].equals(RoomCode.read(turned,h,w)));
            System.out.println("QR "+w+"x"+h+" and rotated 90 degrees OK");
        }
        System.out.println("Android QR decoder OK");
    }
}
