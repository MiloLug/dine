# Lacking entities stash

Framework classes and members that apps call and Dine lacks, which no stage, todo or tracker entry
owns. What crashes osmdroid is in `osmdroid-lacking-entities-stash.md`; everything else the scan
found is here. An entry leaves this file when a stage or a code takes it.

## Source

- One APK so far: osmdroid 6.1.20's demo app (`third_party/apks/OpenStreetMapViewer-release.apk`),
  scanned 2026-12-11. It bundles AndroidX, Material, mapsforge, GeoPackage, androidsvg, ACRA,
  ormlite, apache-commons and requery's sqlite-android, so most entries come from them.
- The provided side: the boot jars artbridge loads (`core-oj`, `apachehttp`, `apache-xml`,
  `bouncycastle`, `core-libart`, `okhttp`, `wolfssljni`) and the gtk build's `api-impl.jar`, built
  before dine-atl 10c8e2ae was committed.
- Every class, method and field reference in the APK's dex was resolved through the named class,
  its superclasses and then its interfaces, matching the name and the full signature, return type
  included, as dex references carry it. A reference counts when the class that makes it is reachable
  from the manifest and the resource XML by class references (6436 of the APK's 12848 classes).
- Not checked against API 29: AndroidX helper classes named `ApiNNImpl` or `ImplNN` with NN above 29
  were dropped by name only. Entries from newer APIs may remain, for example
  `Dialog.getOnBackInvokedDispatcher`, `MediaStore.getPickImagesMaxLimit`, `ContentInfo` and
  `OnReceiveContentListener`.
- Linkage only: whether a path runs is not checked. A method an app class overrides and calls
  through `super` fails only when something calls the override, and ATL's code calls none of the
  methods its own classes lack. Reflection is not seen (AndroidX's `getViewRootImpl` lookup, for
  one).
- Methods that exist and do nothing are left out, except those under "Behaviour gaps", read in the
  ATL source.
- Left out as owned elsewhere: notifications (M8f), saved state (multi-app MA5), display rotation
  ([ATL-196](general-todo.md#atl-196)), GNSS status ([ATL-242](bug-tracker.md#atl-242)), paths and
  storage ([ATL-103](general-todo.md#atl-103)).
- Left out as not gaps: ormlite's optional backends (`javax.persistence`, log4j, slf4j), which it
  looks up by reflection; paths behind API 30+ checks; the 16 `Window.Callback` methods AppCompat's
  wrapper forwards, since ATL calls only those its interface declares; the `locale` system service
  (API 33); `com.j256.ormlite.android.AndroidConnectionSource`, missing from the APK itself.
  `java.lang.ClassValue` (kotlinx.coroutines) is left out too, unverified: kotlinx is expected to
  pick another constructor cache on Android.

## Paths worth checking first

- `Menu` and `MenuItem` lack AOSP 10 methods that AppCompat calls through the
  interface, the same failure as osmdroid's crash: `ToolbarActionBar` calls `Menu.performShortcut`
  and `Menu.setQwertyMode` on key shortcuts.
- `Activity.navigateUpTo` and `shouldUpRecreateTask`, which AndroidX's `NavUtils` calls for Up
  navigation; `Activity.openOptionsMenu`, AppCompatActivity's fallback when the action bar can't
  open the menu.
- `Context.getCodeCacheDir`, `getMainExecutor` and `getOpPackageName`, and `AppOpsManager`'s
  `noteOp`, `noteOpNoThrow`, `noteProxyOp` and `checkOpNoThrow`, which AndroidX's `ContextCompat`,
  `PermissionChecker` and ProfileInstaller call. Whether ProfileInstaller's delayed write, started
  by androidx.startup, reaches `getCodeCacheDir` is not checked.
- osmdroid's own `ViewGroup.onTrackballEvent` (in `MapView`): ATL never calls it.

## Decisions nobody owns

- `apachehttp` sits on the boot classpath and holds `org.apache.commons.logging`, so an app's own
  copy of commons-logging never loads: osmdroid bundles one, 19 classes. Every member the scan found
  missing from the boot copy is called only from the app's own commons-logging classes. That Android 10 keeps `org.apache.http.legacy` off
  its boot classpath is unverified.
- `CoreComponentFactory` (AndroidX) extends the missing `android.app.AppComponentFactory` and is
  the manifest's `appComponentFactory`; whether ATL reads that attribute is not checked.

## Behaviour gaps

- `VelocityTracker`: `computeCurrentVelocity` and `clear` do nothing; `getXVelocity` and
  `getYVelocity` answer the average from the first tracked event to the last in px/s, ignore the
  pointer id, `units` and `maxVelocity`. Callers: osmdroid's `OneFingerZoomOverlay`, AndroidX's
  RecyclerView, ViewPager, customview, core and constraintlayout.
- `MotionEvent.getPressure()` answers 0 and `getHistorySize()` answers 0. osmdroid's bundled
  `MultiTouchController` (pinch zoom) reads both; the effect is not checked.
- `Paint.setStrokeMiter` does nothing; androidsvg, the milstd renderer and AndroidX's
  `VectorDrawableCompat` call it. `Paint.setHinting` does nothing; androidsvg calls it.
- `EdgeEffect` extends `View` in ATL, so its `draw(Canvas)` returns void and AndroidX's
  `draw(Canvas)` with a boolean return doesn't link. `isFinished()` always answers true, so AndroidX
  never reaches that call and draws no overscroll glow. AOSP 10's `EdgeEffect` extends `Object`
  (unverified).
- ACRA, which osmdroid's `OsmApplication` starts, calls `android.text.format.Time` members,
  `Display.getPixelFormat` and `Settings.System.getString` in its report collectors (listed under
  "Missing members"); a crash report through ACRA on Dine is not checked.

## Missing classes

- `Chronometer` and `DateTimeView`, as layout tags: 6 of the APK's layouts use them. Resource names
  are obfuscated; by their shape these are AndroidX's notification templates (not confirmed).
- `android.app.AppComponentFactory` (androidx.core; e.g. `CoreComponentFactory`)
- `android.app.SharedElementCallback$OnSharedElementsReadyListener` (androidx.core; e.g. `ActivityCompat$Api23Impl`)
- `android.graphics.Typeface$CustomFallbackBuilder` (androidx.core; e.g. `TypefaceCompatApi29Impl`)
- `android.graphics.fonts.Font$Builder` (androidx.core; e.g. `TypefaceCompatApi29Impl`)
- `android.graphics.fonts.FontFamily$Builder` (androidx.core; e.g. `TypefaceCompatApi29Impl`)
- `android.graphics.fonts.FontFamily` (androidx.core; e.g. `TypefaceCompatApi29Impl`)
- `android.graphics.fonts.Font` (androidx.core; e.g. `TypefaceCompatApi29Impl`)
- `android.text.PrecomputedText$Params$Builder` (androidx.core; e.g. `PrecomputedTextCompat$Params`)
- `android.text.PrecomputedText$Params` (androidx.core; e.g. `PrecomputedTextCompat$Params`)
- `android.text.PrecomputedText` (androidx.core, androidx.emoji2; e.g. `PrecomputedTextCompat`)
- `android.transition.TransitionManager` (androidx.fragment; e.g. `FragmentTransitionCompat21`)
- `android.util.EventLog` (sqlite-android; e.g. `SQLiteDatabase`)
- `android.view.ActionProvider` (androidx.appcompat; e.g. `MenuItemWrapperICS$ActionProviderWrapper`)
- `android.view.CollapsibleActionView` (androidx.appcompat; e.g. `MenuItemWrapperICS$CollapsibleActionViewWrapper`)
- `android.view.ContentInfo$Builder` (androidx.core; e.g. `ContentInfoCompat$BuilderCompat31Impl`)
- `android.view.ContentInfo` (androidx.core; e.g. `ContentInfoCompat$Compat31Impl`)
- `android.view.DragAndDropPermissions` (androidx.core; e.g. `DragAndDropPermissionsCompat$Api24Impl`)
- `android.view.DragEvent` (androidx.appcompat; e.g. `AppCompatReceiveContentHelper$OnDropApi24Impl`)
- `android.view.ViewStructure` (material; e.g. `TextInputLayout`)
- `android.view.accessibility.AccessibilityEvent` (androidx.appcompat, androidx.core, androidx.customview, androidx.drawerlayout, androidx.recyclerview, androidx.viewpager, material; e.g. `AppCompatButton`)
- `android.view.accessibility.AccessibilityNodeInfo$CollectionInfo` (androidx.core; e.g. `AccessibilityNodeInfoCompat$CollectionInfoCompat`)
- `android.view.accessibility.AccessibilityNodeInfo$CollectionItemInfo` (androidx.core; e.g. `AccessibilityNodeInfoCompat$CollectionItemInfoCompat`)
- `android.view.accessibility.AccessibilityNodeInfo$TouchDelegateInfo` (androidx.core; e.g. `AccessibilityNodeInfoCompat$TouchDelegateInfoCompat`)
- `android.view.accessibility.AccessibilityRecord` (androidx.core; e.g. `AccessibilityEventCompat`)
- `android.view.accessibility.AccessibilityWindowInfo` (androidx.core; e.g. `AccessibilityWindowInfoCompat$Api21Impl`)
- `android.view.animation.AnticipateOvershootInterpolator` (androidx.vectordrawable; e.g. `AnimationUtilsCompat`)
- `android.view.animation.BounceInterpolator` (androidx.constraintlayout, androidx.vectordrawable; e.g. `MotionScene`)
- `android.view.inputmethod.InputContentInfo` (androidx.core; e.g. `InputConnectionCompat`)
- `android.view.textclassifier.TextClassificationManager` (androidx.appcompat; e.g. `AppCompatTextClassifierHelper$Api26Impl`)
- `android.view.textclassifier.TextClassifier` (androidx.appcompat; e.g. `AppCompatTextClassifierHelper$Api26Impl`)
- `android.widget.SimpleCursorAdapter` (androidx.appcompat; e.g. `AlertController$AlertParams`)

## Missing parent classes and interfaces

A class whose parent is missing fails to load.

- `android.app.AppComponentFactory` (androidx.core; e.g. `CoreComponentFactory`)
- `android.transition.Transition$EpicenterCallback` (androidx.fragment; e.g. `FragmentTransitionCompat21$1`)
- `android.view.ActionProvider$VisibilityListener` (androidx.appcompat; e.g. `MenuItemWrapperICS$ActionProviderWrapperJB`)
- `android.view.OnReceiveContentListener` (androidx.core; e.g. `ViewCompat$OnReceiveContentListenerAdapter`)

## Missing members

Grouped by the topmost class of the hierarchy the reference resolved through; `on X` names the
class the app calls it on when that differs. Each line names the libraries whose reachable code
calls it.

- `android.animation.Animator`
  - androidx.transition: `ofObject(Object, Property, TypeConverter, Path)` on ObjectAnimator
- `android.animation.Keyframe`
  - androidx.vectordrawable: `getType()`, `ofInt(float)`, `ofInt(float, int)`, `ofObject(float)`,
    `setInterpolator(TimeInterpolator)`
- `android.animation.LayoutTransition`
  - androidx.transition: `isRunning()`
- `android.animation.PropertyValuesHolder`
  - androidx.transition: `ofObject(Property, TypeConverter, Path)`
- `android.app.ActivityManager`
  - androidx.core: `getLauncherLargeIconSize()`
- `android.app.ActivityOptions`
  - androidx.core: `getLaunchBounds()`, `makeClipRevealAnimation(View, int, int, int, int)`,
    `makeCustomAnimation(Context, int, int)`, `makeTaskLaunchBehind()`,
    `makeThumbnailScaleUpAnimation(View, Bitmap, int, int)`,
    `requestUsageTimeReport(PendingIntent)`, `setLaunchBounds(Rect)`, `update(ActivityOptions)`
- `android.app.AppOpsManager`
  - androidx.core: `checkOpNoThrow(String, int, String)`, `noteOp(String, int, String)`,
    `noteOpNoThrow(String, int, String)`, `noteProxyOp(String, String)`
- `android.app.Dialog`
  - androidx.activity: `addContentView(View, ViewGroup.LayoutParams)`,
    `getOnBackInvokedDispatcher()`
- `android.app.Fragment`
  - androidx.lifecycle: `onActivityCreated(Bundle)`
- `android.app.PendingIntent`
  - androidx.core: `getActivities(Context, int, Intent[], int)`
- `android.app.SearchableInfo`
  - androidx.appcompat: `getHintId()`, `getImeOptions()`, `getInputType()`, `getSearchActivity()`,
    `getSuggestAuthority()`, `getSuggestIntentAction()`, `getSuggestIntentData()`,
    `getSuggestPath()`, `getSuggestSelection()`, `getSuggestThreshold()`, `getVoiceLanguageId()`,
    `getVoiceLanguageModeId()`, `getVoiceMaxResults()`, `getVoicePromptTextId()`,
    `getVoiceSearchEnabled()`, `getVoiceSearchLaunchRecognizer()`,
    `getVoiceSearchLaunchWebSearch()`, `shouldRewriteQueryFromData()`,
    `shouldRewriteQueryFromText()`
- `android.content.BroadcastReceiver`
  - androidx.profileinstaller: `setResultCode(int)`
- `android.content.Context`
  - androidx.activity: `addContentView(View, ViewGroup.LayoutParams)` on Activity,
    `onMultiWindowModeChanged(boolean, Configuration)` on Activity,
    `onPictureInPictureModeChanged(boolean, Configuration)` on Activity
  - androidx.activity, androidx.core: `startIntentSenderForResult(IntentSender, int, Intent, int,
    int, int)` on Activity, `startIntentSenderForResult(IntentSender, int, Intent, int, int, int,
    Bundle)` on Activity
  - androidx.appcompat: `openOptionsMenu()` on Activity
  - androidx.appcompat, androidx.core: `requestDragAndDropPermissions(DragEvent)` on Activity
  - androidx.core: `dispatchKeyShortcutEvent(KeyEvent)` on Activity, `getMainExecutor()`,
    `getOpPackageName()`, `getSystemServiceName(Class)`, `navigateUpTo(Intent)` on Activity,
    `registerReceiver(BroadcastReceiver, IntentFilter, String, Handler, int)`,
    `shouldUpRecreateTask(Intent)` on Activity, `startActivities(Intent[])`,
    `startActivities(Intent[], Bundle)`, `startForegroundService(Intent)`
  - androidx.core, androidx.profileinstaller: `getCodeCacheDir()`
  - androidx.documentfile: `checkCallingOrSelfUriPermission(Uri, int)`
  - androidx.fragment: `dump(String, FileDescriptor, PrintWriter, String[])` on Activity,
    `onCreateContextMenu(ContextMenu, View, ContextMenu.ContextMenuInfo)` on Activity,
    `onCreateView(String, Context, AttributeSet)` on Activity
- `android.content.Intent`
  - androidx.activity: `CREATOR`
  - androidx.core: `makeMainActivity(ComponentName)`
- `android.content.pm.ResolveInfo`
  - androidx.appcompat: `specificIndex`
- `android.content.pm.ShortcutInfo`
  - androidx.core: `getActivity()`, `getCategories()`, `getDisabledMessage()`,
    `getDisabledReason()`, `getExtras()`, `getId()`, `getIntents()`, `getLastChangedTimestamp()`,
    `getLocusId()`, `getLongLabel()`, `getPackage()`, `getRank()`, `getShortLabel()`,
    `getUserHandle()`, `hasKeyFieldsOnly()`, `isCached()`, `isDeclaredInManifest()`, `isDynamic()`,
    `isEnabled()`, `isImmutable()`, `isPinned()`
- `android.content.res.Resources`
  - androidx.appcompat: `getMovie(int)`
  - androidx.core: `getDrawableForDensity(int, int, Resources.Theme)`, `getFloat(int)`
- `android.graphics.Bitmap`
  - androidx.transition: `createBitmap(Picture)`
- `android.graphics.Canvas`
  - androidx.constraintlayout: `drawRGB(int, int, int)`
- `android.graphics.Color`
  - androidx.core: `alpha()`, `convert(ColorSpace)`, `getColorSpace()`, `getComponentCount()`,
    `getComponents()`, `getModel()`, `valueOf(float[], ColorSpace)`
- `android.graphics.Paint`
  - androidsvg: `getTextPath(String, int, int, float, float, Path)`
  - androidx.core: `getFontFeatureSettings()` on TextPaint, `getFontVariationSettings()` on
    TextPaint, `getTextLocales()` on TextPaint, `isElegantTextHeight()` on TextPaint
- `android.graphics.Typeface`
  - androidx.appcompat, androidx.core, material: `create(Typeface, int, boolean)`
- `android.graphics.Typeface$Builder`
  - androidx.core: `<init>(FileDescriptor)`, `setItalic(boolean)`, `setWeight(int)`
- `android.graphics.drawable.Drawable`
  - androidx.appcompat: `createFromStream(InputStream, String)`, `getHotspotBounds(Rect)`,
    `getLayerGravity(int)` on LayerDrawable, `getLayerHeight(int)` on LayerDrawable,
    `getLayerInsetBottom(int)` on LayerDrawable, `getLayerInsetEnd(int)` on LayerDrawable,
    `getLayerInsetLeft(int)` on LayerDrawable, `getLayerInsetRight(int)` on LayerDrawable,
    `getLayerInsetStart(int)` on LayerDrawable, `getLayerInsetTop(int)` on LayerDrawable,
    `getLayerWidth(int)` on LayerDrawable, `getOpticalInsets()`, `resolveOpacity(int, int)`,
    `setLayerInsetBottom(int, int)` on LayerDrawable, `setLayerInsetEnd(int, int)` on LayerDrawable,
    `setLayerInsetLeft(int, int)` on LayerDrawable, `setLayerInsetRight(int, int)` on LayerDrawable,
    `setLayerInsetStart(int, int)` on LayerDrawable, `setLayerInsetTop(int, int)` on LayerDrawable
  - androidx.appcompat, androidx.core: `getOutline(Outline)`, `inflate(Resources, XmlPullParser,
    AttributeSet, Resources.Theme)`
  - androidx.appcompat, androidx.core, androidx.drawerlayout, androidx.vectordrawable:
    `getOpacity()`
  - androidx.appcompat, androidx.core, androidx.vectordrawable: `getTransparentRegion()`,
    `inflate(Resources, XmlPullParser, AttributeSet)`
  - androidx.core: `applyTheme(Resources.Theme)`, `canApplyTheme()`, `getDirtyBounds()`,
    `isAutoMirrored()`
  - androidx.vectordrawable: `clearAnimationCallbacks()` on AnimatedVectorDrawable, `isRunning()` on
    AnimatedVectorDrawable
  - material: `getColorStateList()` on ColorStateListDrawable, `onLayoutDirectionChanged(int)`,
    `setLayerSize(int, int, int)` on LayerDrawable
- `android.graphics.drawable.Drawable$ConstantState`
  - androidx.appcompat, androidx.vectordrawable: `canApplyTheme()`
- `android.graphics.drawable.Icon`
  - androidx.core: `createWithAdaptiveBitmap(Bitmap)`, `createWithContentUri(String)`,
    `createWithData(byte[], int, int)`, `getResId()`, `getResPackage()`, `getType()`, `getUri()`,
    `loadDrawable(Context)`, `setTintList(ColorStateList)`, `setTintMode(PorterDuff.Mode)`
- `android.os.BaseBundle`
  - androidx.core: `getPersistableBundle(String)` on PersistableBundle,
    `putPersistableBundle(String, PersistableBundle)` on PersistableBundle, `putSize(String, Size)`
    on Bundle, `putSizeF(String, SizeF)` on Bundle
- `android.os.Binder`
  - support-v4: `onTransact(int, Parcel, Parcel, int)`
- `android.os.Parcel`
  - sqlite-android: `readException(int, String)`
- `android.os.Trace`
  - androidx.core, androidx.tracing: `beginAsyncSection(String, int)`, `endAsyncSection(String,
    int)`, `setCounter(String, long)`
- `android.provider.MediaStore`
  - androidx.activity: `getPickImagesMaxLimit()`
- `android.provider.Settings$NameValueTable`
  - acra: `getString(ContentResolver, String)` on Settings$System
- `android.text.TextDirectionHeuristics`
  - androidx.core: `ANYRTL_LTR`, `LOCALE`
- `android.text.TextUtils`
  - androidx.fragment, material: `CHAR_SEQUENCE_CREATOR`
- `android.text.format.Time`
  - acra: `format2445()`, `minute`, `normalize(boolean)`, `setToNow()`, `toMillis(boolean)`
- `android.text.method.MetaKeyKeyListener`
  - androidx.emoji2: `adjustMetaAfterKeypress(Spannable)`
- `android.transition.Transition`
  - androidx.fragment: `getTargetIds()`, `getTargetNames()`, `getTargetTypes()`, `getTargets()` on
    TransitionSet, `getTransitionAt(int)` on TransitionSet, `getTransitionCount()` on TransitionSet,
    `removeListener(Transition.TransitionListener)`, `removeTarget(View)`,
    `setEpicenterCallback(Transition.EpicenterCallback)`, `setOrdering(int)` on TransitionSet
- `android.view.Display`
  - acra: `getPixelFormat()`
- `android.view.DisplayCutout`
  - androidx.core: `<init>(Insets, Rect, Rect, Rect, Rect)`, `<init>(Rect, List)`,
    `getBoundingRects()`
- `android.view.Menu`
  - androidx.appcompat: `addSubMenu(CharSequence)`, `isShortcutKey(int, KeyEvent)`,
    `performShortcut(int, KeyEvent, int)`, `setGroupEnabled(int, boolean)`, `setQwertyMode(boolean)`
- `android.view.MenuItem`
  - androidx.appcompat: `getAlphabeticShortcut()`, `getMenuInfo()`, `getNumericShortcut()`
  - androidx.appcompat, androidx.core: `getIntent()`
  - androidx.core: `collapseActionView()`, `getAlphabeticModifiers()`, `getContentDescription()`,
    `getIconTintList()`, `getIconTintMode()`, `getNumericModifiers()`, `getTooltipText()`,
    `setAlphabeticShortcut(char, int)`, `setContentDescription(CharSequence)`,
    `setIconTintMode(PorterDuff.Mode)`, `setNumericShortcut(char, int)`, `setShortcut(char, char,
    int, int)`, `setTooltipText(CharSequence)`
- `android.view.PointerIcon`
  - androidx.core: `create(Bitmap, float, float)`, `load(Resources, int)`
- `android.view.View`
  - androidx.appcompat: `FOCUSED_STATE_SET` on ViewGroup, `beginBatchEdit()` on TextView,
    `dispatchKeyShortcutEvent(KeyEvent)`, `endBatchEdit()` on TextView,
    `getCustomSelectionActionModeCallback()` on
    AutoCompleteTextView/Button/CheckedTextView/EditText/TextView, `getDropDownHorizontalOffset()`
    on Spinner, `getDropDownVerticalOffset()` on Spinner, `getNumStars()` on RatingBar,
    `getOffsetForPosition(float, float)` on TextView, `getPopupBackground()` on Spinner,
    `getPrompt()` on Spinner, `getTextClassifier()` on EditText/TextView,
    `isHorizontallyScrollable()` on TextView, `onDragEvent(DragEvent)` on EditText,
    `onTextContextMenuItem(int)` on EditText, `onWindowSystemUiVisibilityChanged(int)` on ViewGroup,
    `setChildrenDrawingCacheEnabled(boolean)` on ListView, `setDropDownVerticalOffset(int)` on
    Spinner, `setDropDownWidth(int)` on Spinner, `setFontVariationSettings(String)` on TextView,
    `setFrame(int, int, int, int)` on ImageView, `setImageLevel(int)` on ImageButton/ImageView,
    `setImageURI(Uri)` on ImageButton/ImageView, `setLastBaselineToBottomHeight(int)` on TextView,
    `setPopupBackgroundDrawable(Drawable)` on Spinner, `setPrivateImeOptions(String)` on
    AutoCompleteTextView, `setPrompt(CharSequence)` on Spinner, `setTextClassifier(TextClassifier)`
    on EditText/TextView, `setTextLocale(Locale)` on TextView, `setTextLocales(LocaleList)` on
    TextView, `startActionModeForChild(View, ActionMode.Callback, int)` on FrameLayout
  - androidx.appcompat, androidx.coordinatorlayout, androidx.transition, androidx.viewpager,
    material: `verifyDrawable(Drawable)` on ViewGroup/FrameLayout
  - androidx.appcompat, androidx.core: `getAutoSizeMaxTextSize()` on Button/TextView,
    `getAutoSizeMinTextSize()` on Button/TextView, `getAutoSizeTextAvailableSizes()` on
    Button/TextView, `getAutoSizeTextType()` on Button/TextView, `hasOverlappingRendering()` on
    ImageButton/ImageView, `setAutoSizeTextTypeUniformWithConfiguration(int, int, int, int)` on
    Button/TextView, `setAutoSizeTextTypeWithDefaults(int)` on Button/TextView,
    `setFirstBaselineToTopHeight(int)` on TextView
  - androidx.appcompat, androidx.core, androidx.customview:
    `onInitializeAccessibilityEvent(AccessibilityEvent)` on ViewGroup/Button/LinearLayout
  - androidx.appcompat, androidx.core, material:
    `onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo)` on
    ViewGroup/Button/CheckBox/EditText/LinearLayout
  - androidx.appcompat, material: `drawableHotspotChanged(float, float)` on ViewGroup,
    `onHoverEvent(MotionEvent)` on ViewGroup/CheckBox/FrameLayout/ListView,
    `onRtlPropertiesChanged(int)` on ViewGroup/CheckBox/LinearLayout
  - androidx.coordinatorlayout, androidx.core: `isOpaque()`
  - androidx.coordinatorlayout, androidx.recyclerview: `getChildDrawingOrder(int, int)` on ViewGroup
  - androidx.core: `addOnUnhandledKeyEventListener(View.OnUnhandledKeyEventListener)`,
    `cancelDragAndDrop()`, `computeHorizontalScrollOffset()` on FrameLayout,
    `createAccessibilityNodeInfo()`, `dispatchFinishTemporaryDetach()`, `dispatchNestedFling(float,
    float, boolean)`, `dispatchNestedPreFling(float, float)`, `dispatchNestedPreScroll(int, int,
    int[], int[])`, `dispatchNestedScroll(int, int, int, int, int[])`,
    `dispatchStartTemporaryDetach()`, `getAccessibilityNodeProvider()`,
    `getAccessibilityPaneTitle()`, `getCheckMarkDrawable()` on CheckedTextView,
    `getCheckMarkTintList()` on CheckedTextView, `getCheckMarkTintMode()` on CheckedTextView,
    `getClipBounds()`, `getCompoundDrawableTintList()` on TextView, `getCompoundDrawableTintMode()`
    on TextView, `getLabelFor()`, `getLayoutMode()` on ViewGroup, `getNestedScrollAxes()` on
    ViewGroup, `getParentForAccessibility()`, `getScrollIndicators()`, `getTextLocale()` on
    TextView, `getTextMetricsParams()` on TextView, `getTextScaleX()` on TextView,
    `hasExplicitFocusable()`, `hasNestedScrollingParent()`, `isAccessibilityHeading()`,
    `isFocusedByDefault()`, `isImportantForAccessibility()`, `isImportantForAutofill()`,
    `isScreenReaderFocusable()`, `keyboardNavigationClusterSearch(View, int)`,
    `onFinishTemporaryDetach()`, `onRequestSendAccessibilityEvent(View, AccessibilityEvent)` on
    ViewGroup, `onStartTemporaryDetach()`, `postInvalidateOnAnimation(int, int, int, int)`,
    `removeOnUnhandledKeyEventListener(View.OnUnhandledKeyEventListener)`,
    `setAutofillHints(String[])`, `setButtonTintMode(PorterDuff.Mode)` on CompoundButton,
    `setCheckMarkTintList(ColorStateList)` on CheckedTextView,
    `setCheckMarkTintMode(PorterDuff.Mode)` on CheckedTextView,
    `setCompoundDrawableTintMode(PorterDuff.Mode)` on TextView, `setFocusedByDefault(boolean)`,
    `setLayerPaint(Paint)`, `setLayoutMode(int)` on ViewGroup, `setScreenReaderFocusable(boolean)`,
    `setScrollIndicators(int)`, `setTextScaleX(float)` on TextView, `setTransitionGroup(boolean)` on
    ViewGroup, `setZ(float)`, `startDrag(ClipData, View.DragShadowBuilder, Object, int)`,
    `startDragAndDrop(ClipData, View.DragShadowBuilder, Object, int)`, `startNestedScroll(int)`,
    `updateDragShadow(View.DragShadowBuilder)`
  - androidx.core, androidx.recyclerview: `onPopulateAccessibilityEvent(AccessibilityEvent)` on
    ViewGroup, `sendAccessibilityEventUnchecked(AccessibilityEvent)` on ViewGroup
  - androidx.core, material: `getMeasuredHeightAndState()`
  - androidx.fragment: `removeViews(int, int)` on FrameLayout, `removeViewsInLayout(int, int)` on
    FrameLayout
  - androidx.transition: `getChildDrawingOrder(int)` on ViewGroup, `setAnimationMatrix(Matrix)`,
    `setLeftTopRightBottom(int, int, int, int)`, `setTransitionAlpha(float)`,
    `setTransitionVisibility(int)`, `suppressLayout(boolean)` on ViewGroup,
    `transformMatrixToLocal(Matrix)`
  - androidx.transition, material: `invalidateChildInParent(int[], Rect)` on ViewGroup
  - androidx.viewpager: `dispatchPopulateAccessibilityEvent(AccessibilityEvent)` on ViewGroup
  - material: `dispatchProvideAutofillStructure(ViewStructure, int)` on LinearLayout,
    `getLineBounds(int, Rect)` on TextView, `getNumColumns()` on GridView, `getTextCursorDrawable()`
    on EditText, `onProvideAutofillStructure(ViewStructure, int)` on LinearLayout,
    `onProvideAutofillVirtualStructure(ViewStructure, int)` on LinearLayout,
    `onResolvePointerIcon(MotionEvent, int)` on CheckBox, `setImeHintLocales(LocaleList)` on
    EditText, `setMaxEms(int)` on EditText, `setMinEms(int)` on EditText
  - osmdroid: `onTrackballEvent(MotionEvent)` on ViewGroup
- `android.view.View$AccessibilityDelegate`
  - androidx.appcompat, androidx.core, material: `onInitializeAccessibilityNodeInfo(View,
    AccessibilityNodeInfo)`
  - androidx.core: `dispatchPopulateAccessibilityEvent(View, AccessibilityEvent)`,
    `getAccessibilityNodeProvider(View)`, `onInitializeAccessibilityEvent(View,
    AccessibilityEvent)`, `onPopulateAccessibilityEvent(View, AccessibilityEvent)`,
    `onRequestSendAccessibilityEvent(ViewGroup, View, AccessibilityEvent)`,
    `performAccessibilityAction(View, int, Bundle)`, `sendAccessibilityEventUnchecked(View,
    AccessibilityEvent)`
- `android.view.ViewConfiguration`
  - androidx.core: `getScaledHoverSlop()`
- `android.view.ViewGroup$LayoutParams`
  - androidx.core: `setLayoutDirection(int)` on ViewGroup$MarginLayoutParams
- `android.view.ViewParent`
  - androidx.core: `notifySubtreeAccessibilityStateChanged(View, View, int)`
  - androidx.core, androidx.customview: `requestSendAccessibilityEvent(View, AccessibilityEvent)`
- `android.view.ViewPropertyAnimator`
  - androidx.core: `alphaBy(float)`, `getDuration()`, `getInterpolator()`, `getStartDelay()`,
    `rotationX(float)`, `rotationXBy(float)`, `rotationY(float)`, `rotationYBy(float)`,
    `scaleXBy(float)`, `scaleYBy(float)`, `translationYBy(float)`, `translationZ(float)`,
    `translationZBy(float)`, `xBy(float)`, `yBy(float)`, `z(float)`, `zBy(float)`
- `android.view.Window`
  - androidx.core: `requireViewById(int)`
- `android.view.accessibility.AccessibilityManager`
  - androidx.core: `getInstalledAccessibilityServiceList()`,
    `sendAccessibilityEvent(AccessibilityEvent)`
- `android.view.accessibility.AccessibilityNodeInfo`
  - androidx.core: `addAction(AccessibilityNodeInfo.AccessibilityAction)`, `addChild(View)`,
    `addChild(View, int)`, `canOpenPopup()`, `findAccessibilityNodeInfosByText(String)`,
    `findAccessibilityNodeInfosByViewId(String)`, `findFocus(int)`, `focusSearch(int)`,
    `getActionList()`, `getActions()`, `getAvailableExtraData()`, `getBoundsInParent(Rect)`,
    `getBoundsInScreen(Rect)`, `getChild(int)`, `getChildCount()`, `getClassName()`,
    `getCollectionInfo()`, `getCollectionItemInfo()`, `getContentDescription()`,
    `getDrawingOrder()`, `getError()`, `getExtras()`, `getHintText()`, `getInputType()`,
    `getLabelFor()`, `getLabeledBy()`, `getLiveRegion()`, `getMaxTextLength()`,
    `getMovementGranularities()`, `getPackageName()`, `getPaneTitle()`, `getParent()`,
    `getRangeInfo()`, `getStateDescription()`, `getText()`, `getTextSelectionEnd()`,
    `getTextSelectionStart()`, `getTooltipText()`, `getTouchDelegateInfo()`, `getTraversalAfter()`,
    `getTraversalBefore()`, `getUniqueId()`, `getViewIdResourceName()`, `getWindow()`,
    `getWindowId()`, `isAccessibilityFocused()`, `isCheckable()`, `isChecked()`, `isClickable()`,
    `isContentInvalid()`, `isContextClickable()`, `isDismissable()`, `isEditable()`, `isEnabled()`,
    `isFocusable()`, `isFocused()`, `isHeading()`, `isImportantForAccessibility()`,
    `isLongClickable()`, `isMultiLine()`, `isPassword()`, `isScreenReaderFocusable()`,
    `isScrollable()`, `isSelected()`, `isShowingHintText()`, `isTextEntryKey()`,
    `isVisibleToUser()`, `obtain(AccessibilityNodeInfo)`, `obtain(View)`, `obtain(View, int)`,
    `performAction(int)`, `performAction(int, Bundle)`, `recycle()`, `refresh()`,
    `removeAction(AccessibilityNodeInfo.AccessibilityAction)`, `removeChild(View)`,
    `removeChild(View, int)`, `setAccessibilityFocused(boolean)`, `setAvailableExtraData(List)`,
    `setBoundsInParent(Rect)`, `setBoundsInScreen(Rect)`, `setCanOpenPopup(boolean)`,
    `setCollectionInfo(AccessibilityNodeInfo.CollectionInfo)`,
    `setCollectionItemInfo(AccessibilityNodeInfo.CollectionItemInfo)`, `setContentInvalid(boolean)`,
    `setContextClickable(boolean)`, `setDismissable(boolean)`, `setDrawingOrder(int)`,
    `setError(CharSequence)`, `setHeading(boolean)`, `setHintText(CharSequence)`,
    `setImportantForAccessibility(boolean)`, `setInputType(int)`, `setLabelFor(View)`,
    `setLabelFor(View, int)`, `setLabeledBy(View, int)`, `setLiveRegion(int)`,
    `setLongClickable(boolean)`, `setMaxTextLength(int)`, `setMovementGranularities(int)`,
    `setMultiLine(boolean)`, `setPackageName(CharSequence)`, `setPaneTitle(CharSequence)`,
    `setParent(View)`, `setParent(View, int)`, `setPassword(boolean)`,
    `setScreenReaderFocusable(boolean)`, `setSelected(boolean)`, `setShowingHintText(boolean)`,
    `setSource(View)`, `setSource(View, int)`, `setStateDescription(CharSequence)`,
    `setTextEntryKey(boolean)`, `setTooltipText(CharSequence)`,
    `setTouchDelegateInfo(AccessibilityNodeInfo.TouchDelegateInfo)`, `setTraversalAfter(View)`,
    `setTraversalAfter(View, int)`, `setTraversalBefore(View)`, `setTraversalBefore(View, int)`,
    `setUniqueId(String)`, `setViewIdResourceName(String)`
  - androidx.core, material: `setLabeledBy(View)`, `setText(CharSequence)`
- `android.view.accessibility.AccessibilityNodeInfo$AccessibilityAction`
  - androidx.core: `ACTION_DRAG_CANCEL`, `ACTION_DRAG_DROP`, `ACTION_DRAG_START`,
    `ACTION_IME_ENTER`, `ACTION_PRESS_AND_HOLD`, `ACTION_SHOW_TEXT_SUGGESTIONS`
- `android.view.accessibility.AccessibilityNodeInfo$RangeInfo`
  - androidx.core: `getCurrent()`, `getMax()`, `getMin()`, `getType()`, `obtain(int, float, float,
    float)`
- `android.view.animation.Animation`
  - androidx.fragment: `getTransformation(long, Transformation)` on AnimationSet,
    `getTransformation(long, Transformation, float)` on AnimationSet
- `android.view.animation.AnticipateInterpolator`
  - androidx.vectordrawable: `<init>(Context, AttributeSet)`
- `android.view.animation.BaseInterpolator`
  - androidx.core: `<init>(float, float)` on PathInterpolator
  - androidx.vectordrawable: `<init>(Context, AttributeSet)` on DecelerateInterpolator
- `android.view.animation.CycleInterpolator`
  - androidx.vectordrawable: `<init>(Context, AttributeSet)`
- `android.view.animation.OvershootInterpolator`
  - androidx.vectordrawable: `<init>(Context, AttributeSet)`
- `android.view.inputmethod.EditorInfo`
  - androidx.core: `contentMimeTypes`
- `android.view.inputmethod.InputConnection`
  - androidx.core: `commitContent(InputContentInfo, int, Bundle)`
- `android.view.inputmethod.InputConnectionWrapper`
  - androidx.core: `commitContent(InputContentInfo, int, Bundle)`, `performPrivateCommand(String,
    Bundle)`
  - androidx.emoji2: `deleteSurroundingText(int, int)`, `deleteSurroundingTextInCodePoints(int,
    int)`
- `android.widget.EdgeEffect`
  - androidx.core, androidx.recyclerview, androidx.viewpager: `draw(Canvas)`
- `android.widget.ThemedSpinnerAdapter`
  - androidx.appcompat: `getDropDownViewTheme()`, `setDropDownViewTheme(Resources.Theme)`
