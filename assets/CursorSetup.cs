using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;
using System.Collections.Generic;
using Microsoft.Win32;
using System.Windows.Forms;

internal static class CursorSetup {
    // Registry value names of HKCU\Control Panel\Cursors, in scheme order.
    static readonly string[] Slots = "Arrow Help AppStarting Wait Crosshair IBeam NWPen No SizeNS SizeWE SizeNWSE SizeNESW SizeAll UpArrow Hand Pin Person".Split(' ');
    static readonly int[] Sizes = {32, 48, 64, 96, 128};
    // Windows' animated-cursor loader rejects frames with more than four images.
    static readonly int[] AniSizes = {32, 48, 64, 128};
    const string Title = "Revo · 鼠标光标个性化定制程序";
    static readonly string Package = AppDomain.CurrentDomain.BaseDirectory;
    static string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Revo-Cursor-Skin","v1");
    static string Backup { get { return Path.Combine(Root,"original.dat"); } }
    class Entry {
        public RegistryValueKind Kind;
        public string Value;
        public Entry(RegistryValueKind kind,string value){ Kind=kind; Value=value; }
    }

    [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    static extern IntPtr LoadImage(IntPtr h,string file,uint type,int cx,int cy,uint flags);
    [DllImport("user32.dll")] static extern bool DestroyCursor(IntPtr cursor);
    [DllImport("user32.dll",SetLastError=true,CharSet=CharSet.Unicode)]
    static extern bool SystemParametersInfo(uint action,uint param,IntPtr data,uint flags);

#if TEST
    static Entry[] memory = new Entry[17];
    static string testScheme;
    static bool failRefresh;
    static Entry[] Read(){return (Entry[])memory.Clone();}
    static void Write(Entry[] state) {
        memory=(Entry[])state.Clone();
        if(failRefresh){failRefresh=false;throw new IOException("Test refresh failure");}
    }
    static void WriteScheme(string name,string value){
        testScheme = value==null ? null : name+"|"+value;
    }
    static void Reload(Entry[] state){}
#else
    const string KeyPath=@"Control Panel\Cursors";
    const string SchemesPath=@"Control Panel\Cursors\Schemes";
    static Entry[] Read(){
        var result=new Entry[Slots.Length];
        using(var key=Registry.CurrentUser.OpenSubKey(KeyPath,false)){
            if(key==null)throw new IOException("无法读取当前用户的光标设置。");
            for(int i=0;i<Slots.Length;i++){
                object v=key.GetValue(Slots[i],null,RegistryValueOptions.DoNotExpandEnvironmentNames);
                if(v==null) continue;
                var kind=key.GetValueKind(Slots[i]);
                if(kind!=RegistryValueKind.String && kind!=RegistryValueKind.ExpandString)
                    throw new IOException("原光标的设置类型无法备份，已停止。");
                result[i]=new Entry(kind,(string)v);
            }
        }
        return result;
    }
    static void Write(Entry[] state){
        using(var key=Registry.CurrentUser.OpenSubKey(KeyPath,true)){
            if(key==null)throw new IOException("无法写入当前用户的光标设置。");
            for(int i=0;i<Slots.Length;i++){
                if(state[i]==null) key.DeleteValue(Slots[i],false);
                else key.SetValue(Slots[i],state[i].Value,state[i].Kind);
            }
            key.Flush();
        }
        if(!SystemParametersInfo(0x0057,0,IntPtr.Zero,2))
            throw new IOException("Windows 未能刷新光标，错误码 "+Marshal.GetLastWin32Error());
    }
    static void WriteScheme(string name,string value){
        try{
            using(var key=Registry.CurrentUser.CreateSubKey(SchemesPath)){
                if(key==null)return;
                if(value==null) key.DeleteValue(name,false);
                else key.SetValue(name,value,RegistryValueKind.String);
            }
        }catch(Exception){ /* 命名方案只是方便在“鼠标属性”里切换，写入失败不影响本次应用 */ }
    }
    [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    static extern IntPtr LoadCursorFromFile(string path);
    [DllImport("user32.dll",SetLastError=true)]
    static extern bool SetSystemCursor(IntPtr hcur,uint id);
    // Win11 偶尔写完注册表不立刻换到当前会话（参见社区里的光标方案修复工具），
    // 这里对支持 SetSystemCursor 的标准角色再强制重载一次；失败自动忽略。
    static readonly string[] LiveSlots = "Arrow Help AppStarting Wait Crosshair IBeam No SizeNS SizeWE SizeNWSE SizeNESW SizeAll UpArrow Hand".Split(' ');
    static readonly uint[] LiveIds = {32512,32651,32650,32514,32515,32513,32648,32645,32644,32642,32643,32646,32516,32649};
    static void Reload(Entry[] state){
        for(int i=0;i<LiveSlots.Length;i++){
            int slot=Array.IndexOf(Slots,LiveSlots[i]);
            if(slot<0||state[slot]==null||String.IsNullOrEmpty(state[slot].Value))continue;
            try{
                string path=Environment.ExpandEnvironmentVariables(state[slot].Value);
                if(!File.Exists(path))continue;
                IntPtr h=LoadCursorFromFile(path);
                if(h!=IntPtr.Zero)SetSystemCursor(h,LiveIds[i]);
            }catch(Exception){}
        }
    }
#endif
    static string SchemeName(){
        try{
            string f=Path.Combine(Package,"scheme.txt");
            if(File.Exists(f)){
                string name=File.ReadAllText(f,Encoding.UTF8).Trim();
                if(name.Length>0&&name.Length<=80)return name;
            }
        }catch(Exception){}
        return "Revo · 鼠标光标个性化定制程序";
    }
    static string SchemeValue(Entry[] state){
        var parts=new string[Slots.Length];
        for(int i=0;i<Slots.Length;i++)
            parts[i]=(state[i]==null||String.IsNullOrEmpty(state[i].Value))?"":state[i].Value;
        return String.Join(",",parts);
    }
    static void Save(Entry[] entries){
        var lines=new List<string>();
        for(int i=0;i<Slots.Length;i++){
            var e=entries[i];
            lines.Add(Slots[i]+"|"+(e==null?"0|":((int)e.Kind).ToString()+"|"+Convert.ToBase64String(Encoding.UTF8.GetBytes(e.Value))));
        }
        string temp=Path.Combine(Root,Guid.NewGuid().ToString("N")+".tmp");
        File.WriteAllLines(temp,lines,Encoding.UTF8);
        File.Move(temp,Backup);
    }
    // 记住本工具往“指针方案”列表里登记过的名称：多次切换会登记多个名称，
    // 还原时一并移除，避免留下指向备份目录的旧条目。
    static string SchemesLog { get { return Path.Combine(Root,"schemes.txt"); } }
    static void TrackScheme(string name){
        try{
            var list=new List<string>();
            if(File.Exists(SchemesLog))foreach(var n in File.ReadAllLines(SchemesLog,Encoding.UTF8))if(n.Length>0&&!list.Contains(n))list.Add(n);
            if(!list.Contains(name)){list.Add(name);File.WriteAllLines(SchemesLog,list.ToArray(),Encoding.UTF8);}
        }catch(Exception){}
    }
    static void ClearSchemes(){
        try{
            if(File.Exists(SchemesLog))foreach(var n in File.ReadAllLines(SchemesLog,Encoding.UTF8))if(n.Length>0)WriteScheme(n,null);
            if(File.Exists(SchemesLog))File.Delete(SchemesLog);
        }catch(Exception){}
    }
    static Entry[] Load(){
        var lines=File.ReadAllLines(Backup,Encoding.UTF8);
        if(lines.Length!=Slots.Length)throw new IOException("备份不完整，已停止。");
        var result=new Entry[Slots.Length];
        for(int i=0;i<Slots.Length;i++){
            var cols=lines[i].Split('|');
            if(cols.Length!=3||cols[0]!=Slots[i])throw new IOException("备份顺序有误，已停止。");
            if(cols[1]=="0"&&cols[2]=="")continue;
            if(cols[1]!="1"&&cols[1]!="2")throw new IOException("不支持的备份类型。");
            result[i]=new Entry((RegistryValueKind)Int32.Parse(cols[1]),Encoding.UTF8.GetString(Convert.FromBase64String(cols[2])));
        }
        return result;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct IconData { public int icon,x,y; public IntPtr mask,color; }
    [DllImport("user32.dll")] static extern bool GetIconInfo(IntPtr h, out IconData info);
    [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr h);
    // 系统“鼠标指针大小”不是默认的 32 时（CursorBaseSize 为 40–256），Windows 会按新的基准重新采样光标，
    // GetIconInfo 返回的热点可能四舍五入相差 1 个像素（32 时无偏差，实测 40–256 各档最大偏差 1），
    // 所以热点比较允许 ±1 像素的误差；格式、图标/光标类型和越界仍严格校验。
    static void CheckLocation(IntPtr cursor,int n,byte[] data,int pos,string name){
        IconData info;
        if(!GetIconInfo(cursor,out info))throw new IOException("无法读取光标坐标："+name);
        try {
            int hx=data[pos+4]|(data[pos+5]<<8), hy=data[pos+6]|(data[pos+7]<<8);
            if(info.icon!=0||data[pos]!=n)
                throw new IOException("光标格式不正确："+name+" 的 "+n+" 像素档。请重新解压或重新生成套装。");
            if(hx>=n||hy>=n)
                throw new IOException("光标热点越界："+name+" 的 "+n+" 像素档（热点 "+hx+","+hy+"）。请重新生成套装。");
            if(Math.Abs(info.x-hx)>1||Math.Abs(info.y-hy)>1)
                throw new IOException("光标坐标异常："+name+" 的 "+n+" 像素档热点为 "+hx+","+hy+"，Windows 读取为 "+info.x+","+info.y+"。请重新解压后再安装。");
        } finally {
            if(info.mask!=IntPtr.Zero)DeleteObject(info.mask);
            if(info.color!=IntPtr.Zero)DeleteObject(info.color);
        }
    }
    static string[] Check(string folder){
        var files=new string[Slots.Length];
        for(int i=0;i<Slots.Length;i++){
            bool animated=i>=1&&i<=4;
            int[] list=animated?AniSizes:Sizes;
            string ext=animated?".ani":".cur";
            var matches=Directory.GetFiles(folder,(i+1).ToString("00")+"-*"+ext);
            if(matches.Length!=1||!String.Equals(Path.GetExtension(matches[0]),ext,StringComparison.OrdinalIgnoreCase))
                throw new IOException("第 "+(i+1)+" 枚光标缺失或重复，请完整解压。");
            byte[] data=File.ReadAllBytes(matches[0]);
            int start=0;
            if(animated)start=Encoding.ASCII.GetString(data,0,Math.Min(data.Length,256)).IndexOf("icon",StringComparison.Ordinal)+8;
            if((animated&&start<8)||data.Length<start+6+16*list.Length+2||data[start+2]!=2||data[start+4]!=list.Length)
                throw new IOException("光标格式不正确，请重新解压。");
            int entry=start+6;
            foreach(int size in list){
                if(data[entry]!=size||data[entry+1]!=size)throw new IOException("光标尺寸档不完整 "+Path.GetFileName(matches[0]));
                var h=LoadImage(IntPtr.Zero,matches[0],2,size,size,16);
                if(h==IntPtr.Zero)throw new IOException("Windows 无法读取 "+Path.GetFileName(matches[0]));
                try { CheckLocation(h,size,data,entry,Path.GetFileName(matches[0])); } finally { DestroyCursor(h); }
                entry+=16;
            }
            files[i]=matches[0];
        }
        return files;
    }
    static void Archive(){
        File.Move(Backup,Path.Combine(Root,"restored-"+Guid.NewGuid().ToString("N")+".dat"));
    }
    static void Change(Entry[] next,Entry[] previous,bool first){
        try { Write(next); Reload(next); }
        catch(Exception error) {
            try { Write(previous); Reload(previous); }
            catch(Exception failure){
                throw new IOException("切换及回滚均遇到问题，请保留备份并再运行一键还原。"+Backup+" "+failure.Message);
            }
            if(first)Archive();
            throw new IOException("这次更改已回滚。"+error.Message);
        }
    }
    static string Install(string folder){
        var source=Check(folder);
        string dest=Path.Combine(Root,"packs",Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dest);
        var next=new Entry[Slots.Length];
        for(int i=0;i<Slots.Length;i++){
            string file=Path.Combine(dest,(i+1).ToString("00")+"-"+Slots[i]+Path.GetExtension(source[i]));
            File.Copy(source[i],file,false);
            next[i]=new Entry(RegistryValueKind.String,file);
        }
        Check(dest);
        var previous=Read();
        bool first=!File.Exists(Backup);
        if(first) Save(previous);
        Load();
        Change(next,previous,first);
        WriteScheme(SchemeName(),SchemeValue(next));
        TrackScheme(SchemeName());
        return "已应用 "+Slots.Length+" 枚光标，并在鼠标属性的方案列表加入本套名称。\n要恢复首次安装前的光标，请双击任意套装中的“一键还原”。";
    }
    static string Restore(){
        if(!File.Exists(Backup))return "没有待还原的备份，当前光标未改变。";
        var saved=Load();
        Change(saved,Read(),false);
        ClearSchemes();
        Archive();
        return "已还原首次安装前的 "+Slots.Length+" 项光标设置。";
    }
#if TEST
    static void Assert(bool ok){if(!ok)throw new Exception("Self-test failed");}
    static int Main(string[] args){
        Root=Path.Combine(args[0],Guid.NewGuid().ToString("N"));Directory.CreateDirectory(Root);
        memory[0]=new Entry(RegistryValueKind.ExpandString,@"%SystemRoot%\Cursors\aero_arrow.cur");
        memory[3]=new Entry(RegistryValueKind.String,"");
        memory[8]=new Entry(RegistryValueKind.String,@"D:\自定义 皮肤\箭头.cur");
        memory[14]=new Entry(RegistryValueKind.String,@"D:\自定义 皮肤\链接.cur");
        memory[16]=new Entry(RegistryValueKind.String,@"D:\自定义 皮肤\人员.cur");
        var before=Read();
        Restore();Assert(!File.Exists(Backup));
        bool broken=false;try{Install(Root);}catch(IOException){broken=true;}Assert(broken&&!File.Exists(Backup)&&testScheme==null&&!File.Exists(SchemesLog));
        string scheme=SchemeName();
        for(int n=1;n<args.Length;n++){
            Install(args[n]);
            for(int i=0;i<Slots.Length;i++)Assert(File.Exists(memory[i].Value)&&Path.GetFileNameWithoutExtension(memory[i].Value).EndsWith(Slots[i]));
            Assert(testScheme!=null&&testScheme.StartsWith(scheme+"|"));
            Assert(File.Exists(SchemesLog)&&File.ReadAllLines(SchemesLog).Length==1);
            string[] parts=testScheme.Substring(scheme.Length+1).Split(',');
            Assert(parts.Length==Slots.Length);
            for(int i=0;i<Slots.Length;i++)Assert(parts[i]==memory[i].Value);
        }
        if(args.Length==2){
            string initial=memory[0].Value;
            Install(args[1]);
            Assert(initial!=memory[0].Value && File.Exists(memory[0].Value));
        }
        var latest=Read();failRefresh=true;bool failed=false;
        try{Restore();}catch(IOException){failed=true;}
        Assert(failed&&File.Exists(Backup)&&memory[0].Value==latest[0].Value);
        Restore();Restore();
        Assert(!File.Exists(Backup)&&testScheme==null&&!File.Exists(SchemesLog));
        for(int i=0;i<Slots.Length;i++)Assert(before[i]==null?memory[i]==null:memory[i].Value==before[i].Value&&memory[i].Kind==before[i].Kind);
        failRefresh=true;failed=false;
        try{Install(args[1]);}catch(IOException){failed=true;}
        Assert(failed&&!File.Exists(Backup)&&memory[0].Value==before[0].Value);
        Console.WriteLine("PASS: simulated install, switching, scheme registration, restore, rollback, missing files and repeated restore.");
        return 0;
    }
#else
    [STAThread] static int Main(string[] args){
        bool check=args.Length==1&&args[0]=="--check";
        try{
            if(check){Check(Path.Combine(Package,"光标"));return 0;}
            if(args.Length!=0)return 2;
            Directory.CreateDirectory(Root);
            string msg;
            using(var mutex=File.Open(Path.Combine(Root,"switch.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){
#if RESTORE
                msg=Restore();
#else
                msg=Install(Path.Combine(Package,"光标"));
#endif
            }
            MessageBox.Show(msg,Title,MessageBoxButtons.OK,MessageBoxIcon.Information);
            return 0;
        }catch(Exception e){
            if(check)Console.Error.WriteLine(e.Message);
            else MessageBox.Show(e.Message,Title,MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
#endif
}