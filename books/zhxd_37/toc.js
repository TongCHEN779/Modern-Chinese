(function(){var D=[["l","p01.html","例言"],["l","p02.html","中西年份对照表"],["l","p03.html","第一章 厘金制度之起源"],["l","p04.html","第二章 清廷对于厘金税政之措施"],["l","p05.html","第三章 全国厘金税制概要"],["l","p06.html","第四章 全国厘金税制概要（续）"],["l","p07.html","第五章 全国厘金收支概况"],["l","p08.html","第六章 全国厘金收支概况（续）"],["l","p09.html","第七章 江苏浙江安徽三省厘金"],["l","p10.html","第八章 江西湖北湖南三省厘金"],["l","p11.html","第九章 福建广东广西三省厘金（附：台湾省厘金）"],["l","p12.html","第十章 山东河南山西直隶四省厘金"],["l","p13.html","第十一章 陕西甘肃四川云南贵州五省厘金"],["l","p14.html","第十二章 东三省及新疆四省厘金"],["l","p15.html","附录一 统计表"],["l","p16.html","附录二 各省厘票及厘报式样"],["l","p17.html","罗玉东和他的《中国厘金史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
