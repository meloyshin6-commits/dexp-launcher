package studio.varden.setup;

import android.app.Activity;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.provider.Settings;
import android.widget.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import studio.varden.ota.PendingUpdate;
import studio.varden.ota.BootReport;

/** The system wizard owns confirmation. Home can only open the status screen. */
public final class UpdateStatus extends Activity {
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private volatile int generation;
    private LinearLayout body;
    private Illustration art;
    private float unit;
    private boolean asking, inspecting;
    private PendingUpdate review;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        int width=getResources().getDisplayMetrics().widthPixels;
        unit=width/100f;
        FrameLayout root=new FrameLayout(this);
        root.setBackground(new StageArt(-1));
        art=new Illustration(this);
        FrameLayout.LayoutParams box=new FrameLayout.LayoutParams(px(38),px(38),
                Gravity.CENTER_VERTICAL|Gravity.RIGHT);
        box.rightMargin=px(7);
        root.addView(art,box);
        art.showScene(7);
        body=new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        root.addView(body,new FrameLayout.LayoutParams(px(48),-2,Gravity.CENTER_VERTICAL|Gravity.LEFT));
        body.setPadding(px(7),0,px(1),0);
        setContentView(root);
        getWindow().getDecorView().setSystemUiVisibility(5894);
    }

    @Override protected void onResume() { super.onResume(); check(); }
    @Override protected void onPause() {
        ++generation;
        asking=false;
        review=null;
        super.onPause();
    }
    @Override protected void onDestroy() {
        worker.shutdownNow();
        art.dispose();
        super.onDestroy();
    }
    @Override public void onBackPressed() {
        if (asking || inspecting) check(); else finish();
    }

    private boolean supported() {
        int flags=getApplicationInfo().flags;
        UserManager users=getSystemService(UserManager.class);
        return Build.VERSION.SDK_INT==31 && "DZ-432".equalsIgnoreCase(Build.MODEL)
                && (flags&ApplicationInfo.FLAG_SYSTEM)!=0
                && getPackageManager().checkSignatures("android",getPackageName())
                    ==PackageManager.SIGNATURE_MATCH
                && users!=null && users.isSystemUser()
                && Settings.Global.getInt(getContentResolver(),Settings.Global.DEVICE_PROVISIONED,0)==1;
    }

    private void check() {
        int token=++generation;
        asking=inspecting=false;
        review=null;
        page("Проверяем систему","Получаем состояние обновления Android.");
        worker.execute(()->{
            PendingUpdate.Engine engine=null;
            try {
                if (supported()) engine=new SystemUpdatePort();
            } catch (RuntimeException | LinkageError unavailable) {
                // Refuse to offer an action without access to the platform service.
            }
            PendingUpdate current=new PendingUpdate(engine);
            runOnUiThread(()->{
                if (token!=generation) return;
                review=current;
                switch (current.status) {
                    case PENDING_REBOOT:
                        page("До перезагрузки","Android подготовил новую версию. Пока приставка не перезагрузилась, можно оставить текущую систему.");
                        button("Назад",this::finish);
                        button("Отменить обновление",this::confirm);
                        button("Проверить загрузку",this::inspectBoot);
                        break;
                    case IDLE:
                        result("Нет отложенных обновлений","Android не сообщает о подготовленном переходе. Восстановление после установки требует совместимого заводского образа.");
                        break;
                    case BUSY:
                        result("Идёт обновление","Android выполняет системную операцию. Дождись её завершения и проверь состояние ещё раз.");
                        break;
                    default:
                        result("Статус недоступен","Нет доступа к службе обновлений Android. Отмена недоступна. Наличие резервной копии не подтверждено.");
                }
            });
        });
    }

    private void confirm() {
        if (review==null || review.status!=PendingUpdate.Status.PENDING_REBOOT) return;
        asking=true;
        page("Оставить текущую версию?","Android отменит переход на подготовленную систему. Для установки этого обновления его придётся подготовить заново.");
        button("Назад",this::check);
        button("Да, отменить обновление",this::withdraw);
    }

    private void withdraw() {
        if (!asking || review==null || !hasWindowFocus()) return;
        asking=false;
        final PendingUpdate session=review;
        review=null;
        final int token=++generation;
        page("Проверяем отмену","Дождись ответа Android. Не выключай приставку.");
        worker.execute(()->{
            PendingUpdate.Result outcome=session.cancel(true,()->generation==token);
            boolean currentSelected=outcome==PendingUpdate.Result.IDLE_REPORTED
                    && generation==token && readBoot().stayingOnCurrentSlot();
            runOnUiThread(()->{
                if (generation!=token) return;
                switch (outcome) {
                    case IDLE_REPORTED:
                        if(currentSelected)
                            result("Переход отменён","Android завершил отмену. Загрузчик выбрал текущий слот для следующего запуска.");
                        else
                            result("Проверь загрузку","Служба обновлений завершила операцию. Выбор текущего слота для следующего запуска не подтверждён. Пока не перезагружай приставку.");
                        break;
                    case NOT_SENT:
                        result("Запрос не отправлен","Статус изменился или недоступен. Проверь его ещё раз.");
                        break;
                    default:
                        result("Отмена не подтверждена","Не перезагружай приставку, пока не проверишь состояние в системном мастере обновлений.");
                }
            });
        });
    }

    private BootReport readBoot() {
        boolean platform=false;
        try { platform=supported(); } catch (RuntimeException | LinkageError denied) {}
        return new BootReport(new BootReader(platform));
    }

    private static String slotName(int slot) {
        return slot==0 ? "A" : slot==1 ? "B" : "нет данных";
    }
    private void inspectBoot() {
        int token=++generation;
        inspecting=true;
        review=null;
        page("Проверяем загрузку","Читаем параметры Android и загрузчика. Разделы не изменяются.");
        worker.execute(()->{
            BootReport report=readBoot();
            runOnUiThread(()->{
                if(token!=generation)return;
                String scheme, merge;
                switch(report.scheme){
                    case VIRTUAL: scheme="Virtual A/B";break;
                    case PHYSICAL: scheme="Обычная A/B";break;
                    case AB_UNKNOWN: scheme="A/B, тип не определён";break;
                    case CONFLICT: scheme="Показания расходятся";break;
                    default: scheme="Нет данных о схеме обновлений";
                }
                switch(report.merge){
                    case MERGING: merge="идёт объединение";break;
                    case SNAPSHOTTED: merge="подготовлены";break;
                    case CANCELLED: merge="объединение прервано";break;
                    case NONE: merge="нет активных снимков";break;
                    default: merge="нет данных";
                }
                page("Загрузка и возврат",scheme+"\nТекущий слот — "+slotName(report.current)
                        +"\nСледующий запуск — "+slotName(report.next)
                        +"\nСнимки — "+merge+"\nРабочий слот — "
                        +(report.confirmed?"подтверждён":"не подтверждён"));
                String advice=report.conflict?"Проверь состояние ещё раз. Выбор слота не подтверждён." :
                    report.merge==BootReport.Merge.MERGING?"Дождись окончания объединения. Не выключай питание." :
                    report.scheme==BootReport.Scheme.VIRTUAL?"После объединения снимков прежняя версия может быть недоступна." :
                    "Второй слот сам по себе не гарантирует возврат.";
                text(advice+" Восстановление DEXP с внешнего носителя не проверено.",1.48f,0xffd5e1fa,false);
                button("Назад",this::check);
                button("Обновить данные",this::inspectBoot);
            });
        });
    }

    private int px(float n){return Math.round(n*unit);}
    private void text(String s,float size,int color,boolean bold){
        TextView line=new TextView(this);
        line.setText(s);line.setTextColor(color);line.setTextSize(0,unit*size);
        if(bold)line.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        line.setPadding(0,0,0,px(1.55f));
        body.addView(line);
    }
    private void page(String heading,String message){
        body.removeAllViews();
        text(heading,3.05f,Color.WHITE,true);
        text(message,1.59f,0xffd5e1fa,false);
    }
    private void result(String title,String message){
        page(title,message);
        button("Назад",this::finish);
        button("Проверить снова",this::check);
        button("Проверить загрузку",this::inspectBoot);
    }
    private void style(Button b,boolean focused){
        GradientDrawable bg=new GradientDrawable(GradientDrawable.Orientation.TL_BR,focused?
                new int[]{0xffffffff,0xffd5e6ff}:new int[]{0x3ba9caff,0x258ba2db});
        bg.setCornerRadius(1.4f*unit);
        bg.setStroke(Math.max(1,px(.1f)),focused?Color.WHITE:0x38d4e5ff);
        b.setBackground(bg);
        b.setTextColor(focused?0xff101c37:Color.WHITE);
    }
    private void button(String label,Runnable action){
        Button b=new Button(this);
        b.setText(label);b.setAllCaps(false);b.setTextSize(0,1.5f*unit);
        b.setFilterTouchesWhenObscured(true);
        b.setFocusable(true);b.setFocusableInTouchMode(true);
        b.setOnFocusChangeListener((v,f)->style(b,f));
        b.setOnClickListener(v->{if(hasWindowFocus() && b.getParent()==body)action.run();});
        style(b,false);
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(px(35),px(4.65f));
        params.topMargin=px(.85f);
        body.addView(b,params);
        if(body.findFocus()==null)b.requestFocus();
    }
}
