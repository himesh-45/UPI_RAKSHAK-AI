package app.upirakshak.check;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

/**
 * Receives text the user selected ("Check with UPI Rakshak") or shared, and
 * opens the web app, which checks it straight away. Nothing is read or sent
 * until the user picks this option.
 */
public class CheckActivity extends Activity {
    static final String SITE = "https://upi-rakshak-ai.onrender.com/";
    private static final int MAX_CHARS = 1500; // keeps the link a safe length

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        String text = receivedText(getIntent());
        if (text == null || text.trim().isEmpty()) {
            Toast.makeText(this, "No text to check", Toast.LENGTH_SHORT).show();
        } else {
            open(text.trim());
        }
        finish();
    }

    private String receivedText(Intent intent) {
        CharSequence value = null;
        if (Intent.ACTION_PROCESS_TEXT.equals(intent.getAction())) {
            value = intent.getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT);
        } else if (Intent.ACTION_SEND.equals(intent.getAction())) {
            value = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
        }
        return value == null ? null : value.toString();
    }

    private void open(String text) {
        if (text.length() > MAX_CHARS) {
            text = text.substring(0, MAX_CHARS);
        }
        Uri link = Uri.parse(SITE).buildUpon().appendQueryParameter("text", text).build();
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, link));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "No browser found", Toast.LENGTH_LONG).show();
        }
    }
}
