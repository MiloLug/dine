// SPDX-License-Identifier: MIT
package probe;

import android.system.Os;
import java.lang.ref.CleanupDomain;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * A thread waits for the one connection of an ATL SQLiteConnectionPool, which nobody gives back. The pool has no
 * database behind it, so none of ATL's natives are needed.
 */
final class Sqlite {
    static final int PRIMARY = 2; // CONNECTION_FLAG_PRIMARY_CONNECTION_AFFINITY

    static void run(String tag, boolean stop) throws Exception {
        Native.attachers(); // loads the library, which has SystemClock's native
        Class<?> type = Class.forName("android.database.sqlite.SQLiteConnectionPool");
        Class<?> configurationType = Class.forName("android.database.sqlite.SQLiteDatabaseConfiguration");
        Constructor<?> constructor = type.getDeclaredConstructor(configurationType);
        constructor.setAccessible(true);
        Object configuration = configurationType.getConstructor(String.class, int.class).newInstance(":memory:", 0);
        Object pool = constructor.newInstance(configuration);
        constructor = Class.forName("android.database.sqlite.SQLiteConnection").getDeclaredConstructor(type, configurationType, int.class, boolean.class);
        constructor.setAccessible(true);
        Object connection = constructor.newInstance(pool, configuration, 0, true);
        field(pool, "mIsOpen").setBoolean(pool, true);
        @SuppressWarnings("unchecked") Map<Object, Object> acquired = (Map<Object, Object>) field(pool, "mAcquiredConnections").get(pool);
        acquired.put(connection, Class.forName(type.getName() + "$AcquiredConnectionStatus").getEnumConstants()[0]);
        Method wait = type.getDeclaredMethod("waitForConnection", String.class, int.class, Class.forName("android.os.CancellationSignal"));
        wait.setAccessible(true);

        ThreadGroup group = new ThreadGroup(Thread.currentThread().getThreadGroup().getParent(), "app");
        if (stop) {
            new CleanupDomain(group);
            Native.setTag(group, 0xd0);
        }
        AtomicInteger tid = new AtomicInteger();
        AtomicBoolean got = new AtomicBoolean();
        Thread waiter = new Thread(group, () -> {
            tid.set(Os.gettid());
            try {
                wait.invoke(pool, "", PRIMARY, null);
                got.set(true);
            } catch (ReflectiveOperationException e) {
                // its app has ended
            }
        });
        waiter.setDaemon(true);
        waiter.start();
        while (waiter.getState() != Thread.State.TIMED_WAITING) {
            if (!waiter.isAlive()) throw new IllegalStateException("the thread doesn't wait");
            Thread.sleep(1);
        }
        long before = cpuNanos(tid.get());
        waiter.interrupt();
        Thread.sleep(1000);
        long ms = (cpuNanos(tid.get()) - before) / 1_000_000;
        Driver.out(tag, "after an interruption the wait " + (ms < 100 ? "goes on" : "SPINS: " + ms + " ms of a second"));

        boolean ok = ms < 100;
        if (stop) {
            long t0 = System.nanoTime();
            Native.stopApp(group);
            waiter.join(20_000);
            ms = (System.nanoTime() - t0) / 1_000_000;
            boolean queued = field(pool, "mConnectionWaiterQueue").get(pool) != null;
            Driver.out(tag, "ended=" + !waiter.isAlive() + " ms=" + ms + " still-queued=" + queued);
            ok &= !waiter.isAlive() && !queued && !got.get() && ms >= 4900;
        } else {
            ok &= waiter.isAlive();
        }
        Driver.out(tag, ok ? "ok" : "FAILED");
    }

    private static Field field(Object object, String name) throws Exception {
        Field field = object.getClass().getDeclaredField(name);
        field.setAccessible(true);
        return field;
    }

    private static long cpuNanos(int tid) throws Exception {
        return Long.parseLong(new String(Files.readAllBytes(Paths.get("/proc/self/task/" + tid + "/schedstat"))).split(" ")[0]);
    }
}
