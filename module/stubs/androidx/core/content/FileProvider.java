package androidx.core.content;

import android.content.Context;
import android.net.Uri;
import java.io.File;

/** コンパイル専用スタブ（実行時は公式 APK の AndroidX FileProvider を参照）。 */
public class FileProvider {
    public static Uri getUriForFile(Context context, String authority, File file) {
        return null;
    }
}
