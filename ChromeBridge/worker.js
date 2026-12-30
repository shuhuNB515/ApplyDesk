chrome.action.onClicked.addListener(async tab=>{
 if(!/^https:\/\/www\.zhipin\.com\/web\/geek\/jobs?(?:[/?#]|$)/.test(tab.url||''))return;
 await chrome.scripting.executeScript({target:{tabId:tab.id},files:['export.js']});
});