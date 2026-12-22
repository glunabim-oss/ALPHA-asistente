using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Globalization;

namespace Alpha {
    // All data belongs to a local Windows profile. All queries use bound parameters.
    internal sealed class ProjectStore : IDisposable {
        const string Lib = "winsqlite3.dll";
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl, CharSet=CharSet.Unicode,ExactSpelling=true)]
        static extern int sqlite3_open16(string path,out IntPtr db);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl,CharSet=CharSet.Unicode,ExactSpelling=true)]
        static extern int sqlite3_prepare16_v2(IntPtr db,string sql,int size,out IntPtr stmt,IntPtr tail);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl,CharSet=CharSet.Unicode,ExactSpelling=true)]
        static extern int sqlite3_bind_text16(IntPtr stmt,int ix,string val,int n,IntPtr destructor);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl)] static extern int sqlite3_step(IntPtr s);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl)] static extern int sqlite3_finalize(IntPtr s);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl)] static extern IntPtr sqlite3_column_text16(IntPtr s,int i);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl)] static extern int sqlite3_column_count(IntPtr s);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl)] static extern IntPtr sqlite3_errmsg16(IntPtr db);
        [DllImport(Lib, CallingConvention=CallingConvention.Cdecl)] static extern int sqlite3_close(IntPtr db);
        IntPtr db;
        internal static readonly string Root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"GELA","ALPHA");
        public ProjectStore() {
            Directory.CreateDirectory(Root);
            Check(sqlite3_open16(Path.Combine(Root,"alpha.sqlite"),out db));
            Run("PRAGMA busy_timeout=3000");
            Run("PRAGMA foreign_keys=ON");
            Run("PRAGMA secure_delete=ON");
            Run("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE)");
            Run("CREATE TABLE IF NOT EXISTS fields (p TEXT REFERENCES projects(id), k TEXT, v TEXT NOT NULL, PRIMARY KEY(p,k))");
            Run("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, p TEXT REFERENCES projects(id), role TEXT NOT NULL, body TEXT NOT NULL, stamp TEXT NOT NULL)");
            Run("CREATE INDEX IF NOT EXISTS history ON messages(p,id)");
            Run("INSERT OR IGNORE INTO projects VALUES ('home','Personal')");
        }
        void Check(int code) {
            if(code!=0) throw new IOException("Memoria local: "+(db==IntPtr.Zero?"No se pudo abrir":Marshal.PtrToStringUni(sqlite3_errmsg16(db))));
        }
        List<string[]> Run(string sql,params string[] values) {
            IntPtr st;
            Check(sqlite3_prepare16_v2(db,sql,-1,out st,IntPtr.Zero));
            var result = new List<string[]>();
            try {
                for(int j=0;j<values.Length;j++)
                    Check(sqlite3_bind_text16(st,j+1,values[j]??"",-1,new IntPtr(-1)));
                int step;
                while((step=sqlite3_step(st))==100) {
                    var row=new string[sqlite3_column_count(st)];
                    for(int k=0;k<row.Length;k++) row[k]=Marshal.PtrToStringUni(sqlite3_column_text16(st,k))??"";
                    result.Add(row);
                }
                if(step!=101) Check(step);
                return result;
            } finally { sqlite3_finalize(st); }
        }
        public List<string[]> Projects(){return Run("SELECT id,name FROM projects ORDER BY rowid");}
        public string Create(string name){
            string id=Guid.NewGuid().ToString("N");
            Run("INSERT INTO projects VALUES(?,?)",id,name);
            return id;
        }
        public string Read(string p,string k){
            var a=Run("SELECT v FROM fields WHERE p=? AND k=?",p,k);
            return a.Count==0?"":a[0][0];
        }
        public void Put(string p,string k,string v){Run("INSERT OR REPLACE INTO fields VALUES(?,?,?)",p,k,v);}
        public List<string[]> History(string p){
            return Run("SELECT role,body,stamp FROM (SELECT id,role,body,stamp FROM messages WHERE p=? ORDER BY id DESC LIMIT 80) ORDER BY id",p);
        }
        public void Add(string p,string role,string body){
            Run("INSERT INTO messages(p,role,body,stamp) VALUES(?,?,?,?)",p,role,body,DateTime.Now.ToString("dd/MM HH:mm",CultureInfo.InvariantCulture));
        }
        public void Clear(string p){Run("DELETE FROM messages WHERE p=?",p);}
        public void Dispose(){if(db!=IntPtr.Zero){sqlite3_close(db);db=IntPtr.Zero;}}
    }
}
