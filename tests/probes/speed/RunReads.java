// SPDX-License-Identifier: MIT
import java.lang.ref.CleanupDomain;
import java.util.Locale;
import java.util.TimeZone;

/**
 * What reading a default costs with -Xone-process: on a thread of no app, of a run that follows the VM's, and of a run
 * with its own.
 */
public final class RunReads {
    static void getZone(int n) {
        for (int i = 0; i < n; i++) {
            Speed.object = TimeZone.getDefault();
        }
    }

    static void time(String who) {
        time("get-locale " + who, Speed::getLocale);
        time("get-zone " + who, RunReads::getZone);
        time("get-property " + who, Speed::getProperty);
    }

    static void time(String name, Speed.Load load) {
        Speed.measure(load, Speed.SAMPLE_NS);
        double[] values = Speed.measure(load, Speed.SAMPLE_NS);
        for (int unit = 0; unit < values.length; unit++) {
            Speed.report(name + " " + Speed.UNITS[unit], values[unit]);
        }
    }

    static void inRun(Runnable body) throws InterruptedException {
        ThreadGroup group = new ThreadGroup("reads");
        new CleanupDomain(group);
        Thread thread = new Thread(group, body);
        thread.start();
        thread.join();
    }

    public static void main(String[] args) throws InterruptedException {
        System.loadLibrary("dinespeed");
        Thread.sleep(1000); // as in Speed
        time("no app");
        inRun(() -> time("the VM's"));
        inRun(() -> {
            Locale.setDefault(Locale.JAPAN);
            TimeZone.setDefault(TimeZone.getTimeZone("Asia/Tokyo"));
            System.setProperty("java.io.tmpdir", "/own");
            time("its own");
        });
    }
}
