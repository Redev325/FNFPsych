package backend;

import openfl.net.FileReference;
import haxe.io.Path;

/**
 * Browser fallback for code that normally reads/writes files through sys.io.File.
 * Reads are restricted to assets included in the build. Writes are downloaded
 * through the browser's standard file-save prompt.
 */
class WebFile
{
	public static function getContent(path:String):String
	{
		return openfl.utils.Assets.getText(path);
	}

	public static function saveContent(path:String, content:String):Void
	{
		var fileName = Path.withoutDirectory(path);
		if(fileName == null || fileName.length == 0) fileName = "download.txt";
		var reference = new FileReference();
		reference.save(content, fileName);
	}
}
