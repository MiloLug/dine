// SPDX-License-Identifier: MIT
import dalvik.system.VMDebug;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.locks.ReentrantLock;

/**
 * Without arguments, times every load; the GC pauses are in ART's own lines about the explicit GCs. With a load's name
 * and a number of operations, runs only that, for an instruction count from outside.
 */
public final class Speed {
    interface Load {
        void run(int n);
    }

    static final String[] TIMED = {"while", "do-if", "synchronized", "reentrant-lock", "get-property", "get-locale",
        "global-ref", "global-ref-1000"};
    static final int BATCH = 50000;
    // short, as the phone slows down once it is warm
    static final int SAMPLES = 5;
    static final long SAMPLE_NS = 200000000L;
    static final String[] UNITS = {"ns", "instructions", "cycles"};
    static final int EXPLICIT_GCS = 20;

    static final Object lock = new Object();
    static final ReentrantLock reentrant = new ReentrantLock();
    static long done;
    static int number;
    static Object object;
    static volatile boolean allocating = true;

    static final class Node {
        Node next;
        byte[] data = new byte[128];
    }

    // each node of the ring keeps one replaced node alive, so a GC has old objects that changed
    static final Node[] ring = new Node[1 << 15];
    static int at;

    static native long[] counters();

    static native void globalRefPairs(int n);

    static native void globalRefsAmongLive(int n);

    static void whileLoop(int n) {
        int i = 0;
        int sum = 0;
        while (i < n) {
            sum += i;
            i++;
        }
        number = sum;
    }

    static void doIfLoop(int n) {
        int i = 0;
        int sum = 0;
        do {
            sum += i;
            i++;
        } while (i != n);
        number = sum;
    }

    static void synchronizedBlock(int n) {
        for (int i = 0; i < n; i++) {
            synchronized (lock) {
                number = i;
            }
        }
    }

    static void reentrantLock(int n) {
        for (int i = 0; i < n; i++) {
            reentrant.lock();
            number = i;
            reentrant.unlock();
        }
    }

    static void getProperty(int n) {
        for (int i = 0; i < n; i++) {
            object = System.getProperty("java.io.tmpdir");
        }
    }

    static void getLocale(int n) {
        for (int i = 0; i < n; i++) {
            object = Locale.getDefault();
        }
    }

    static void allocate(int n) {
        for (int i = 0; i < n; i++) {
            Node node = new Node();
            Node old = ring[at];
            if (old != null) {
                old.next = null;
                node.next = old;
            }
            ring[at] = node;
            at = (at + 1) & (ring.length - 1);
        }
    }

    static double[] measure(Load load, long atLeast) {
        long ops = 0;
        long[] before = counters();
        long start = System.nanoTime();
        long spent;
        do {
            load.run(BATCH);
            ops += BATCH;
            spent = System.nanoTime() - start;
        } while (spent < atLeast);
        long[] after = counters();
        done += ops;
        if (after == null) {
            return new double[] {(double) spent / ops};
        }
        return new double[] {(double) spent / ops, (double) (after[0] - before[0]) / ops,
            (double) (after[1] - before[1]) / ops};
    }

    static void time(String name) {
        Load load = load(name);
        measure(load, SAMPLE_NS);
        double[][] samples = new double[SAMPLES][];
        for (int i = 0; i < SAMPLES; i++) {
            samples[i] = measure(load, SAMPLE_NS);
        }
        for (int unit = 0; unit < samples[0].length; unit++) {
            double[] values = new double[SAMPLES];
            for (int i = 0; i < SAMPLES; i++) {
                values[i] = samples[i][unit];
            }
            Arrays.sort(values);
            report(name + " " + UNITS[unit], values[SAMPLES / 2]);
        }
    }

    static void report(String name, double value) {
        System.out.println(String.format(Locale.ROOT, "speed %s: %.4f", name, value));
    }

    static Load load(String name) {
        switch (name) {
            case "while": return Speed::whileLoop;
            case "do-if": return Speed::doIfLoop;
            case "synchronized": return Speed::synchronizedBlock;
            case "reentrant-lock": return Speed::reentrantLock;
            case "get-property": return Speed::getProperty;
            case "get-locale": return Speed::getLocale;
            case "global-ref": return Speed::globalRefPairs;
            case "global-ref-1000": return Speed::globalRefsAmongLive;
            case "allocate": return Speed::allocate;
            default: throw new IllegalArgumentException(name);
        }
    }

    static void count(String name, int n) {
        Load load = load(name);
        VMDebug.startAllocCounting();
        load.run(n);
        VMDebug.stopAllocCounting();
        System.out.println("allocated " + VMDebug.getAllocCount(VMDebug.KIND_THREAD_ALLOCATED_OBJECTS));
    }

    static long stat(String name) {
        return Long.parseLong(VMDebug.getRuntimeStat("art.gc." + name));
    }

    static void gc() throws InterruptedException {
        long count = stat("gc-count");
        long ms = stat("gc-time");
        long blocking = stat("blocking-gc-time");
        done = 0;
        time("allocate");
        count = stat("gc-count") - count;
        report("gc per million nodes", count * 1e6 / done);
        report("gc ms each", (double) (stat("gc-time") - ms) / Math.max(count, 1));
        report("gc blocking ms", stat("blocking-gc-time") - blocking);

        Thread allocator = new Thread(() -> {
            while (allocating) {
                allocate(1000);
            }
        }, "allocator");
        allocator.start();
        for (int i = 0; i < EXPLICIT_GCS; i++) {
            Thread.sleep(50);
            Runtime.getRuntime().gc();   // System.gc() may skip the GC
        }
        allocating = false;
        allocator.join();
    }

    public static void main(String[] args) throws InterruptedException {
        System.loadLibrary("dinespeed");
        // Dine's launch ends, and the VM's daemons, which drop global references as they start
        Thread.sleep(1000);
        if (args.length == 2) {
            count(args[0], Integer.parseInt(args[1]));
            return;
        }
        for (String name : TIMED) {
            time(name);
        }
        gc();
    }
}
