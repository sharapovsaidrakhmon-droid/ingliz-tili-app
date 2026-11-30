package uz.inglizcha.noldan;

import java.security.MessageDigest;

/** Subscription ID of a phone: 8 Crockford base32 characters (XXXX-XXXX) from SHA-256 of the raw phone id. */
public final class Ids {
    private Ids() {
    }

    public static String fromRaw(String raw) {
        try {
            byte[] h = MessageDigest.getInstance("SHA-256").digest(("ingliz-noldan|" + raw).getBytes("UTF-8"));
            long n = 0;
            for (int i = 0; i < 5; i++) n = (n << 8) | (h[i] & 0xff);
            String abc = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
            StringBuilder b = new StringBuilder();
            for (int i = 7; i >= 0; i--) {
                b.append(abc.charAt((int) ((n >> (5 * i)) & 31)));
                if (i == 4) b.append('-');
            }
            return b.toString();
        } catch (Exception e) {
            return "";
        }
    }
}
