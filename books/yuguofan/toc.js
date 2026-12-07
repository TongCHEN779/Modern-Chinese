(function(){var D=[["l","p01.html","作者序"],["l","p02.html","编译者前言"],["l","p03.html","常用书目及简称"],["g","辑一　论《红楼梦》"],["l","p04.html","阅读《红楼梦》"],["l","p05.html","虚构的石头与石头的虚构"],["l","p06.html","《红楼》说文学"],["l","p07.html","《红楼梦》里的悲剧与家庭——林黛玉悲剧形象新论"],["g","辑二　论《西游记》"],["l","p08.html","《西游记》的叙事结构与第九回的问题"],["l","p09.html","源流、版本、史诗与寓言——英译本《西游记》导论"],["g","附录"],["l","p10.html","《西游记》：虚构的形成和接受的过程"],["l","p11.html","《西游记》英译的问题"],["l","p12.html","朝圣行——论《神曲》与《西游记》"],["l","p13.html","宗教与中国文学——论《西游记》的“玄道”"],["g","辑三　其他"],["l","p14.html","先知·君父·缠足"],["l","p15.html","乡音已改——自由民教育的比较观"],["l","p16.html","宗教研究与文学史"],["l","p17.html","释情"],["l","p18.html","余国藩重要学术著作年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
