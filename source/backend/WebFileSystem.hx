package backend;

/**
 * Limited browser-side filesystem facade.
 * HTML5 builds cannot enumerate or modify arbitrary folders, so directory
 * queries return empty results and existence checks look only at packaged assets.
 */
class WebFileSystem
{
	public static function exists(path:String):Bool
	{
		return openfl.utils.Assets.exists(path);
	}

	public static function isDirectory(path:String):Bool
	{
		return false;
	}

	public static function readDirectory(path:String):Array<String>
	{
		return [];
	}

	public static function createDirectory(path:String):Void
	{
		// Browsers do not expose arbitrary folder creation to local HTML games.
	}

	public static function deleteFile(path:String):Void
	{
		// Browser builds cannot delete arbitrary local files.
	}
}
