package id.web.ptijs.simlahan

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.net.URI
import java.net.URLDecoder

class NativeTilesTest {
    @Test fun xyzOrderAndTmsRowsAreExplicit() {
        val spec=JSONObject().put("url","https://{s}.tiles.example/{z}/{y}/{x}/{-y}{r}.png?key=keep")
        assertEquals("https://a.tiles.example/2/1/3/2.png?key=keep",NativeTiles.url(spec,2,3,1))
    }
    @Test fun wmsUsesMercatorBoundsAndPreservesProviderQuery() {
        val spec=JSONObject().put("wms","https://tiles.example/wms?token=keep&SRS=wrong&version=1.3.0").put("layers","before,after")
        val query=URI(NativeTiles.url(spec,1,1,0)).rawQuery.split('&').associate { val v=it.split('=',limit=2); URLDecoder.decode(v[0],"UTF-8") to URLDecoder.decode(v[1],"UTF-8") }
        assertEquals("keep",query["token"]); assertEquals("EPSG:3857",query["SRS"]); assertEquals("1.1.1",query["VERSION"])
        assertEquals("before,after",query["LAYERS"])
        val box=query.getValue("BBOX").split(',').map(String::toDouble)
        listOf(0.0,0.0,20037508.342789244,20037508.342789244).forEachIndexed { i,value -> assertEquals(value,box[i],.000001) }
    }
    @Test fun insecureCredentialsAndInvalidTilesAreRejected() {
        for(url in listOf("http://tiles.example/{z}/{x}/{y}","https://user:secret@tiles.example/{z}/{x}/{y}","file:///tmp/{x}")) assertNull(NativeTiles.url(JSONObject().put("url",url),0,0,0))
        val spec=JSONObject().put("url","https://tiles.example/{z}/{x}/{y}")
        assertNull(NativeTiles.url(spec,2,4,0)); assertNull(NativeTiles.url(spec,-1,0,0))
        assertNotEquals(NativeTiles.key(spec),NativeTiles.key(spec.copyObject().put("url","https://other.example/{x}")))
    }
}
