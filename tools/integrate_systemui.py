"""Wire the Varden static library into an Android 12 TV SystemUI source checkout.
Dry run by default. Refuse ambiguous, missing, or previously applied anchors.
"""
from pathlib import Path
import argparse

BASE='src/com/android/systemui/'
VD=BASE+'volume/VolumeDialogImpl.java'
NT=BASE+'statusbar/tv/notifications/TvNotificationHandler.java'
TOAST=BASE+'toast/SystemUIToast.java'
LIB='studio.varden.systemui.SystemPanels'
VOLUME="""
    private studio.varden.systemui.SystemPanels mVarden;
    private boolean closeVarden() {
        if (mVarden == null || !mVarden.clear()) return false;
        mController.notifyVisible(false);
        return true;
    }

    private boolean showVarden() {
        if (mShowing || mIsAnimatingDismiss || mSafetyWarning != null || mState == null
                || mState.activeStream != AudioManager.STREAM_MUSIC
                || mState.zenMode != Global.ZEN_MODE_OFF || mKeyguard.isKeyguardLocked()
                || mController.getAudioManager().isVolumeFixed()) return false;
        final StreamState ss = mState.states.get(AudioManager.STREAM_MUSIC);
        if (ss == null || ss.dynamic) return false;
        if (mVarden == null) mVarden = new studio.varden.systemui.SystemPanels(mContext);
        return mVarden.volume(WindowManager.LayoutParams.TYPE_VOLUME_OVERLAY,
                ss.levelMin, ss.levelMax, ss.level, ss.muted);
    }
"""
TVHOOK="""
        if (mVardenReady && mNotifications.indexOfKey(sbn.getId()) < 0
                && sbn.getUserId() == android.app.ActivityManager.getCurrentUser()) {
            mVarden.posted(sbn, rankingMap,
                    android.view.WindowManager.LayoutParams.TYPE_STATUS_BAR_SUB_PANEL);
        }
"""

def patch(folder):
    files={name:(folder/name).read_text() for name in ('Android.bp',VD,NT,TOAST)}
    if any('VardenSystemPanels' in text or LIB in text for text in files.values()):
        raise ValueError('Existing integration detected. Use a clean staging tree.')
    def edit(file,old,new):
        if files[file].count(old)!=1:
            raise ValueError('Unsupported SystemUI revision at '+file+' / '+old[:60])
        files[file]=files[file].replace(old,new)
    prefix='    static_libs: [\n        "WindowManager-Shell",'
    bp=files['Android.bp']
    anchor='name: "SystemUI-core",'
    if bp.count(anchor)!=1 or prefix not in bp.split(anchor)[1].split('\n}')[0]:
        raise ValueError('Missing SystemUI-core dependency block')
    edit('Android.bp',prefix,prefix+'\n        "VardenSystemPanels",')
    edit(VD,'    private State mState;', '    private State mState;\n'+VOLUME)
    edit(VD,'        initSettingsH();\n        mShowing = true;',"""        initSettingsH();
        if (showVarden()) {
            mController.notifyVisible(true);
            return;
        }
        closeVarden();
        mShowing = true;""")
    edit(VD,'        mState = state;',"""        mState = state;
        if (mVarden != null && mVarden.visible() && !showVarden()) closeVarden();""")
    edit(VD,'    protected void dismissH(int reason) {',"""    protected void dismissH(int reason) {
        if (closeVarden() && !mShowing && mSafetyWarning == null) {
            mHandler.removeMessages(H.DISMISS);
            return;
        }""")
    for anchor in ('    public void destroy() {','        public void onConfigurationChanged() {',
                   '    private void showSafetyWarningH(int flags) {'):
        edit(VD,anchor,anchor+'\n'+(' '*(len(anchor)-len(anchor.lstrip())+4))+'closeVarden();')
    field='    private final NotificationListener mNotificationListener;'
    edit(NT,field,field+'\n    private final '+LIB+' mVarden;\n    private boolean mVardenReady;')
    edit(NT,'        super(context);','        super(context);\n        mVarden = new '+LIB+'(context);')
    edit(NT,'        mNotifications.put(sbn.getId(), sbn);',TVHOOK+'        mNotifications.put(sbn.getId(), sbn);')
    cond='        if (mNotifications.contains(sbn.getId())) {'
    edit(NT,cond,'        mVarden.removed(sbn);\n'+cond)
    edit(NT,'    public void onNotificationsInitialized() {\n        // noop',
         '    public void onNotificationsInitialized() {\n        mVardenReady = true;')
    edit(TOAST,'        return toastView;','        '+LIB+'.toast(mContext, toastView, textView);\n        return toastView;')
    return files

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path,help='frameworks/base/packages/SystemUI')
    cli.add_argument('--apply',action='store_true',help='write into a staging checkout')
    a=cli.parse_args()
    files=patch(a.folder)
    for name,value in files.items():
        if a.apply:(a.folder/name).write_text(value)
        print('Applied' if a.apply else 'Ready',name)
