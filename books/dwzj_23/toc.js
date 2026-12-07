(function(){var D=[["l","p01.html","引言 家国牵羁"],["l","p02.html","第一章 大宗与小宗"],["l","p03.html","第二章 遥远的兴藩"],["l","p04.html","第三章 空位期"],["l","p05.html","第四章 新朝的新政"],["l","p06.html","第五章 议礼之争"],["l","p07.html","第六章 血溅左顺门"],["l","p08.html","第七章 尊威与责任"],["l","p09.html","第八章 大洗牌"],["l","p10.html","第九章 更定祀典"],["l","p11.html","第十章 文星·将星"],["l","p12.html","第十一章 唯一的南巡"],["l","p13.html","第十二章 从宫怨到宫变"],["l","p14.html","第十三章 河套是个套"],["l","p15.html","第十四章 乱军与边祸"],["l","p16.html","第十五章 倭寇与海寇"],["l","p17.html","第十六章 权相与忠仆"],["l","p18.html","第十七章 青词宰相"],["l","p19.html","第十八章 “二龙不相见”"],["l","p20.html","第十九章 孤独的晚年"],["l","p21.html","主要参考书目"],["l","p22.html","初版后记"],["l","p23.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
