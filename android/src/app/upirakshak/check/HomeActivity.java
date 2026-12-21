package app.upirakshak.check;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Simple home screen that explains how to use the text-selection option. */
public class HomeActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        int pad = (int) (24 * getResources().getDisplayMetrics().density);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(pad, pad * 2, pad, pad);
        page.setGravity(Gravity.CENTER_HORIZONTAL);
        page.setBackgroundColor(0xFFF6F5F1);

        TextView title = new TextView(this);
        title.setText("UPI Rakshak");
        title.setTextSize(28);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextColor(0xFF1A1A22);
        page.addView(title);

        TextView steps = new TextView(this);
        steps.setText("\nCheck a suspicious message before you act:\n\n"
                + "1. Press and hold the message text to select it.\n"
                + "2. Tap \u22EE (More) in the pop-up menu.\n"
                + "3. Choose \"Ask UPI Rakshak\".\n\n"
                + "Nothing is checked until you choose it. In apps that offer Share, "
                + "\"UPI Rakshak\" also appears in the Share list.");
        steps.setTextSize(16);
        steps.setTextColor(0xFF1A1A22);
        steps.setLineSpacing(0, 1.2f);
        page.addView(steps);

        Button open = new Button(this);
        open.setText("Open UPI Rakshak");
        open.setOnClickListener(v ->
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(CheckActivity.SITE))));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = pad;
        page.addView(open, params);

        setContentView(page);
    }
}
