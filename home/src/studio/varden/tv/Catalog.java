package studio.varden.tv;
import org.json.*;
import java.util.*;
import java.util.regex.*;
final class Catalog {
 static String[] sources={"ivi","start","kion"};
 static String[] urls={"https://www.ivi.ru/","https://start.ru/","https://kion.ru/"};
 static String str(JSONObject o,String key){return o==null||o.isNull(key)?"":o.optString(key,"");}
 static String img(JSONObject o,String key){return str(o.optJSONObject(key),"image_1x");}
 static JSONArray arr(JSONObject o,String key){JSONArray a=o==null?null:o.optJSONArray(key);return a==null?new JSONArray():a;}
 static JSONObject root(int n,String html)throws Exception{
  String pat=n==0?"window\\.__INITIAL_STATE__\\s*=\\s*":"<script[^>]+id=[\"']"+(n==1?"__NEXT_DATA__":"kion-state")+"[\"'][^>]*>\\s*";
  Matcher m=Pattern.compile(pat).matcher(html);
  if(!m.find())throw new Exception("No public catalogue");
  return (JSONObject)new JSONTokener(html.substring(m.end())).nextValue();
 }
 static int priority(String title) {
  String t=title.toLowerCase(Locale.ROOT);
  if(t.contains("детск")||t.contains("мульт")||t.contains("регистрац"))return 2;
  if(t.contains("популяр")||t.contains("топ")||t.contains("хиты")||t.contains("хит "))return 0;
  return 1;
 }
 static String score(int source,JSONObject x){
  JSONObject group=x.optJSONObject("ratings");
  double r=source==0?x.optDouble("ivi_rating_10",0):source==1?x.optDouble("rating_start",0):group==null?0:group.optDouble("mts",0);
  return r>0&&r<=10?String.format(Locale.ROOT,"%.1f",r):"";
 }
 final JSONArray out=new JSONArray();final HashSet<String> seen=new HashSet<>();
 void add(int n,JSONObject x,String slug,String url,String art,String genre,String year,String age)throws Exception{
  String title=str(x,"title");
  if(out.length()>=20||title.trim().isEmpty()||title.length()>100||!slug.matches("[a-zA-Z0-9_-]+")||!art.startsWith("https://")||!seen.add(url))return;
  if(age.matches("[0-9]+"))age+="+";
  out.put(new JSONObject().put("service",sources[n]).put("name",title).put("url",url).put("image",art).put("rating",score(n,x)).put("genre",genre).put("year",year).put("age",age));
 }
 JSONArray parse(int n,String html)throws Exception{
  JSONObject r=root(n,html);
  if(n==0){
   JSONObject map=r.getJSONObject("common").getJSONObject("content"),genres=r.optJSONObject("genres");
   List<JSONObject> items=new ArrayList<>();
   for(Iterator<String> it=map.keys();it.hasNext();){JSONObject x=map.optJSONObject(it.next());if(x!=null)items.add(x);}
   Map<String,Integer> rank=new HashMap<>();
   JSONObject blocks=r.optJSONObject("pagesBlocks");
   if(blocks!=null){
    JSONObject labels=blocks.optJSONObject("blocks"), placed=blocks.optJSONObject("blocksItems");
    if(labels!=null&&placed!=null){
     List<String> ids=new ArrayList<>();for(Iterator<String> it=labels.keys();it.hasNext();)ids.add(it.next());
     Collections.sort(ids);
     for(String id:ids)if(priority(str(labels.optJSONObject(id),"title"))==0){
      JSONArray top=arr(placed,id);
      for(int k=0;k<top.length();k++){
       JSONObject entry=top.optJSONObject(k);if(entry!=null&&"video".equals(str(entry,"type")))rank.putIfAbsent(str(entry,"id"),k);
      }
     }
    }
   }
   Collections.sort(items,(a,b)->{
    int ar=rank.getOrDefault(str(a,"id"),9999),br=rank.getOrDefault(str(b,"id"),9999);
    return ar!=br?Integer.compare(ar,br):Integer.compare(b.optInt("year"),a.optInt("year"));
   });
   for(JSONObject x:items){
    String slug=str(x,"hru");JSONArray pics=arr(x,"posters");
    for(int i=0;i<pics.length();i++){
     JSONObject p=pics.getJSONObject(i);if(!"poster-horizontal".equals(str(p,"type")))continue;
     String g=genres==null?"":str(genres.optJSONObject(arr(x,"genres").optString(0)),"title");
     add(n,x,slug,urls[0]+"watch/"+slug,str(p,"url")+"/1280x720/?q=85",g,str(x,"year"),str(x,"restrict"));
    }
   }
  }else{
   JSONArray shelves=new JSONArray();
   if(n==1)shelves=r.getJSONObject("props").getJSONObject("pageProps").getJSONArray("mainData");
   else for(Iterator<String> it=r.keys();it.hasNext();){
    String k=it.next();if(k.contains("/pages/MAIN"))shelves=r.getJSONObject(k).getJSONObject("body").getJSONArray("shelves");
   }
   for(int pass=0;pass<3;pass++)for(int i=0;i<shelves.length()&&out.length()<20;i++){
    String label=str(shelves.optJSONObject(i),"title");
    if(priority(label)!=pass||label.trim().equalsIgnoreCase("Продолжить просмотр"))continue;
    JSONArray items=arr(shelves.optJSONObject(i),"items");
    for(int j=0;j<items.length();j++){
     JSONObject x=items.optJSONObject(j);if(x==null)continue;
     if(n==1){
      String slug=str(x,"alias"),art=img(x,"background");if(!art.startsWith("/poster/"))continue;
      add(n,x,slug,urls[n]+"watch/"+slug,"https://api.start.ru"+art,str(arr(x,"genres").optJSONObject(0),"title"),str(x,"year"),str(x,"rating_age"));
     }else{
      JSONObject link=x.optJSONObject("link");boolean series="SERIES".equals(str(link,"linkType"));
      String slug=str(link,series?"seriesSlug":"movieSlug");
      add(n,x,slug,urls[n]+(series?"serial/":"film/")+slug,str(x,"backgroundImageUrl"),arr(x,"genreNames").optString(0,""),str(x,"releaseYear"),str(x,"ageRestriction"));
     }
    }
   }
  }
  if(out.length()==0)throw new Exception("Empty feed");
  return out;
 }
}
