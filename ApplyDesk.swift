import Cocoa
import WebKit
final class Desk: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKDownloadDelegate {
 let home=URL(string:"http://127.0.0.1:18563/")!
 let web=WKWebView(frame:.zero)
 let window=NSWindow(contentRect:NSRect(x:0,y:0,width:1440,height:900),styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
 var child:Process?
 func applicationDidFinishLaunching(_ n:Notification){
  NSApp.appearance=NSAppearance(named:.darkAqua)
  let bar=NSMenu();NSApp.mainMenu=bar
  let app=NSMenu();bar.addItem(withTitle:"投简",action:nil,keyEquivalent:"").submenu=app
  app.addItem(withTitle:"退出投简",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
  let edit=NSMenu(title:"编辑");bar.addItem(withTitle:"编辑",action:nil,keyEquivalent:"").submenu=edit
  for (name,sel,key) in [("撤销","undo:","z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")] {edit.addItem(withTitle:name,action:Selector(sel),keyEquivalent:key)}
  window.title="投简 · 求职网申助手";window.minSize=NSSize(width:1000,height:640);window.center();window.setFrameAutosaveName("ApplyDeskWindow")
  web.uiDelegate=self;web.navigationDelegate=self;web.underPageBackgroundColor = .black;window.contentView=web;window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true);check(0)
 }
 func check(_ n:Int){
  var request=URLRequest(url:home);request.timeoutInterval=1;request.cachePolicy = .reloadIgnoringLocalCacheData
  URLSession.shared.dataTask(with:request){_,response,_ in DispatchQueue.main.async{
    if let r=response as? HTTPURLResponse,r.value(forHTTPHeaderField:"X-ApplyDesk")=="1" {self.web.load(request);return}
    if n==0 && response==nil {
      let p=Process();p.executableURL=Bundle.main.executableURL!.deletingLastPathComponent().appendingPathComponent("desk-service");p.currentDirectoryURL=Bundle.main.resourceURL;p.environment=["PATH":"/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin","HOME":NSHomeDirectory()];self.child=p;try? p.run()
    }
    if n>120 || response != nil {let alert=NSAlert();alert.messageText="工作台无法启动，请检查安装包或 18563 端口占用。";alert.runModal();NSApp.terminate(nil);return}
    DispatchQueue.main.asyncAfter(deadline:.now()+0.2){self.check(n+1)}
  }}.resume()
 }
 func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool{true}
 func applicationWillTerminate(_ n:Notification){if let p=child,p.isRunning{p.terminate()}}
 func webView(_ w:WKWebView,runJavaScriptConfirmPanelWithMessage message:String,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping (Bool)->Void){let a=NSAlert();a.messageText="投简";a.informativeText=message;a.addButton(withTitle:"取消");a.addButton(withTitle:"确认");completionHandler(a.runModal() == .alertSecondButtonReturn)}
 func webView(_ w:WKWebView,runJavaScriptAlertPanelWithMessage message:String,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping ()->Void){let a=NSAlert();a.messageText=message;a.runModal();completionHandler()}
 func webView(_ w:WKWebView,runOpenPanelWith p:WKOpenPanelParameters,initiatedByFrame f:WKFrameInfo,completionHandler:@escaping ([URL]?)->Void){let panel=NSOpenPanel();panel.allowsMultipleSelection=p.allowsMultipleSelection;completionHandler(panel.runModal() == .OK ? panel.urls:nil)}
 func webView(_ w:WKWebView,decidePolicyFor a:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void){if a.shouldPerformDownload && a.request.url?.scheme=="blob" {decisionHandler(.download);return};decisionHandler(a.request.url==home ? .allow:.cancel)}
 func webView(_ w:WKWebView,navigationAction:WKNavigationAction,didBecome download:WKDownload){download.delegate=self}
 func download(_ download:WKDownload,decideDestinationUsing response:URLResponse,suggestedFilename:String,completionHandler:@escaping(URL?)->Void){let panel=NSSavePanel();panel.nameFieldStringValue=suggestedFilename;completionHandler(panel.runModal() == .OK ? panel.url:nil)}
}
let app=NSApplication.shared,desk=Desk();app.setActivationPolicy(.regular);app.delegate=desk;app.run()
