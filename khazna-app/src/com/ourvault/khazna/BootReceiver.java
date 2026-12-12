package com.ourvault.khazna;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

/** After a restart (e.g. a power cut), the vault turns itself back on if it was on. */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        SharedPreferences p = c.getSharedPreferences("khazna", Context.MODE_PRIVATE);
        if ("vault".equals(p.getString("role", "")) && p.getBoolean("vaultOn", false)) {
            TransferService.command(c, TransferService.VAULT_ON, null);
        }
    }
}
