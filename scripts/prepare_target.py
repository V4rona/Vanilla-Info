"""Prepare an isolated Minecraft target for the Fabric CI matrix.

Run in a fresh checkout. The original source is the 1.21.11 implementation.
Only generated build inputs in that checkout are changed.
"""
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

mc = sys.argv[1]
parts = tuple(map(int, mc.split(".")))
v = (parts + (0, 0, 0))[:3]
if not (v >= (1, 16, 5) and v <= (1, 21, 11)):
    raise SystemExit("Unsupported target: " + mc)

def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "V4rona/Vanilla-Info (https://github.com/V4rona/Vanilla-Info)"})
            with urllib.request.urlopen(req, timeout=60) as response:
                return response.read()
        except (OSError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)

def write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

java = 8 if v < (1,17,0) else 16 if v < (1,18,0) else 17 if v < (1,20,5) else 21
maven = "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/"
if mc == "1.21.11":
    yarn = "1.21.11+build.3"
    api = "0.141.1+1.21.11"
elif mc == "1.21.1":
    yarn = "1.21.1+build.3"
    api = "0.115.6+1.21.1"
else:
    mappings = json.loads(get("https://meta.fabricmc.net/v2/versions/yarn/" + mc))
    if not mappings:
        raise SystemExit("No Yarn mappings for " + mc)
    yarn = max(mappings, key=lambda x: x["build"])["version"]
    query = urllib.parse.urlencode({"game_versions": json.dumps([mc]), "loaders": json.dumps(["fabric"])})
    versions = json.loads(get("https://api.modrinth.com/v2/project/P7dR8mSH/version?" + query))
    available = {x.text for x in ET.fromstring(get(maven + "maven-metadata.xml")).findall("./versioning/versions/version")}
    candidates = [x for x in versions if x["version_type"] == "release" and x["version_number"] in available]
    if not candidates:
        raise SystemExit("No released Fabric API in Maven for " + mc)
    api = max(candidates, key=lambda x: x["date_published"])["version_number"]
print(f"Minecraft={mc}, Yarn={yarn}, Fabric API={api}, Java={java}")

# Detect the actual umbrella mod ID (older Fabric API releases used 'fabric').
api_path = urllib.parse.quote(api, safe="")
api_bytes = get(maven + api_path + "/fabric-api-" + api_path + ".jar")
with zipfile.ZipFile(io.BytesIO(api_bytes)) as z:
    api_id = json.loads(z.read("fabric.mod.json"))["id"]

build = Path("build.gradle").read_text()
build = build.replace("vanilla-info-1.21.11", "vanilla-info-" + mc)
build = build.replace("com.mojang:minecraft:1.21.11", "com.mojang:minecraft:" + mc)
build = build.replace("1.21.11+build.3", yarn).replace("0.141.1+1.21.11", api)
# Use Java 21 to run Gradle, but target the original Minecraft Java version.
gradle_java = "VERSION_1_8" if java == 8 else f"VERSION_{java}"
build = build.replace("VERSION_21", gradle_java).replace("options.release = 21", f"options.release = {java}")
write("build.gradle", build)

meta_path = "src/main/resources/fabric.mod.json"
meta = json.loads(Path(meta_path).read_text())
meta["depends"]["minecraft"] = mc
meta["depends"]["java"] = ">=" + str(java)
meta["depends"].pop("fabric-api", None)
meta["depends"][api_id] = ">=" + api.split("+")[0]

src_path = "src/main/java/dev/vanillainfo/VanillaInfo.java"
src = Path(src_path).read_text()
if v < (1,21,6):
    src = src.replace("import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;\nimport net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;", "import net.fabricmc.fabric.api.client.rendering.v1.HudRenderCallback;")
    src = src.replace("import net.minecraft.util.Identifier;\n", "").replace("import net.minecraft.client.render.RenderTickCounter;\n", "")
    src = re.sub(r'HudElementRegistry\.attachElementBefore\(VanillaHudElements\.CHAT,\s*Identifier\.of\("vanillainfo", "indicators"\), this::render\);', "HudRenderCallback.EVENT.register((context, ticks) -> render(context));", src)
    src = src.replace("DrawContext context, RenderTickCounter ticks", "DrawContext context")
    # Match the user-tested 1.21.1 alignment.
    src = src.replace("(context.getScaledWindowWidth() - dayWidth) / 2,", "((context.getScaledWindowWidth() - dayWidth) / 2) + 1,")

if v < (1,20,0):
    src = src.replace("import net.minecraft.client.gui.DrawContext;", "import net.minecraft.client.util.math.MatrixStack;")
    src = src.replace("DrawContext context", "MatrixStack context")
    src = src.replace("context.drawTextWithShadow(client.textRenderer, ", "client.textRenderer.drawWithShadow(context, ")
    src = src.replace("context.getScaledWindowWidth()", "client.getWindow().getScaledWidth()")
    src = src.replace("context.getScaledWindowHeight()", "client.getWindow().getScaledHeight()")

if v < (1,19,3):
    src = src.replace("client.getCurrentFps()", "dev.vanillainfo.mixin.MinecraftClientAccessor.vanillainfo$getFps()")
    write("src/main/java/dev/vanillainfo/mixin/MinecraftClientAccessor.java", """package dev.vanillainfo.mixin;

import net.minecraft.client.MinecraftClient;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(MinecraftClient.class)
public interface MinecraftClientAccessor {
    @Accessor("currentFps")
    static int vanillainfo$getFps() {
        throw new AssertionError("Mixin not applied");
    }
}
""")
    meta["mixins"] = ["vanillainfo.mixins.json"]
    write("src/main/resources/vanillainfo.mixins.json", json.dumps({
        "required": True, "minVersion": "0.8", "package": "dev.vanillainfo.mixin",
        "compatibilityLevel": "JAVA_" + str(java),
        "client": ["MinecraftClientAccessor"], "injectors": {"defaultRequire": 1}
    }, indent=2) + "\n")

write(src_path, src)
write(meta_path, json.dumps(meta, indent=2) + "\n")
write("build-target.json", json.dumps({"minecraft": mc, "yarn": yarn, "fabric_api": api, "java": java, "loader": "0.18.4"}, indent=2) + "\n")
