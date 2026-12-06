(function(){var D=[["g","上册·第一编 总论"],["l","p01.html","第一章 明史在史学上之位置"],["l","p02.html","第二章 明史体例 附明代系统表"],["g","上册·第二编 各论"],["l","p03.html","第一章 开国"],["l","p04.html","第二章 靖难"],["l","p05.html","第三章 夺门"],["l","p06.html","第四章 议礼"],["l","p07.html","第五章 万历之荒怠"],["l","p08.html","第六章 天崇两朝乱亡之炯鉴"],["l","p09.html","第七章 南明之颠沛"],["g","下册·第三编 总论"],["l","p10.html","第一章　清史在史学上之位置"],["l","p11.html","第二章　清史体例"],["l","p12.html","第三章　清代种族及世系"],["l","p13.html","第四章　八旗制度考实"],["g","下册·第四编 各论"],["l","p14.html","第一章　开国"],["l","p15.html","第二章　巩固国基"],["l","p16.html","第三章　全盛"],["l","p17.html","第四章　嘉道守文"],["l","p18.html","第五章　咸同之转危为安"],["g","下册"],["l","p19.html","附：俄还伊犁始末"],["l","p20.html","孟森先生学术年表"],["l","p21.html","述孟森先生"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
