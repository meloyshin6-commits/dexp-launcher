package studio.varden.diagnostics;
import java.util.*;
// SHA-256 from the pinned H618 and Radxa reference files. No vendor code bundled.
final class Reference {
 static final Map<String,String> APOLLO=new HashMap<>(), RADXA=new HashMap<>();
 static {
  APOLLO.put("media_codecs.xml","92db5dab000c0899352084fcc3d6e7cd4b55bd20be3947888d41c494e451c83f");
  APOLLO.put("media_codecs_allwinner_video.xml","7de54b4c7dd4124fb707467005e4a75a1dc89a8230e64279c86756f6c151e108");
  APOLLO.put("media_codecs_performance.xml","e6beb24a74fd410b8ebad9de897a7bc0456e56169deaa11a9a8ad8816f8222ea");
  APOLLO.put("fw_adid.bin","1a54cd5f56552b1df20ae20377194ea1e0b1c6e65df8873c3d6a5ab0f4760828");
  APOLLO.put("fw_adid_u03.bin","6c7cc9d899d2a4e5b91b0f009aa6679498131adc27d220b96ec162536370a190");
  APOLLO.put("fw_patch.bin","b2aed2bd05b164c69083bd8d7948e24179abc9d13645d505ad6461a43c484501");
  APOLLO.put("fw_patch_table.bin","ccd6aed4e6dcbba9846a6c3f3a8a9a02241b03e347c699e1000564892dc75413");
  APOLLO.put("fw_patch_table_u03.bin","3673ace12aa00ea5fcd0a214c0fe2c3298714cd8f5c36ee6c43ea26ff2de90ea");
  APOLLO.put("fw_patch_u03.bin","196c51021db2b9d085f505c0db2d0db0c43f3f89dd679cc04ab745548dbb28ae");
  APOLLO.put("aic_userconfig.txt","6162430851df5c9d0023c3de54ef6fee94bd195ba193da162dff1862d4e0a156");
  APOLLO.put("fmacfw.bin","21f7d850379d51b230fcbe3013ad132fa15f9e72df6fc89ac9ceaa94edfa6c7a");
  RADXA.put("aic_userconfig.txt","d90dd36fb8a9768fa71b1cf918da8a6c50024468f34c45d006319648999437f3");
  RADXA.put("fmacfw.bin","df2e3df3a1aca6f8b891d841a95d144bc4fdb1348e3ba8e5a411c2551716f33c");
  RADXA.put("fw_adid.bin","1a54cd5f56552b1df20ae20377194ea1e0b1c6e65df8873c3d6a5ab0f4760828");
  RADXA.put("fw_adid_u03.bin","6c7cc9d899d2a4e5b91b0f009aa6679498131adc27d220b96ec162536370a190");
  RADXA.put("fw_patch.bin","d9e164c90fd76f767bb7f5d5041a1e0f7b69096d7a408ff605920f909207ee14");
  RADXA.put("fw_patch_table.bin","38d572126d767d2fe34b011076675195ddcb108c67dbaca0c14dbc9dc9617964");
  RADXA.put("fw_patch_table_u03.bin","0b1f6c1f1c845e3b0665a1bd1a5cd433d55bd24b79a86bbb6b06c8446453e1a1");
  RADXA.put("fw_patch_u03.bin","5f024e0b80802a30797d5afb3d06e3a8d02efe74d7ed0f7d4ee807093a579067");
 }
}
