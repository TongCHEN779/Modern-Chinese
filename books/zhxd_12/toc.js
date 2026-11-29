(function(){var D=[["l","p01.html","前记"],["l","p02.html","《乐府诗选》序"],["l","p03.html","乐府歌辞的拼凑和分割"],["l","p04.html","汉魏诗里的偏义复词"],["l","p05.html","说“公输与鲁班”"],["l","p06.html","说“小子无官职，衣冠仕洛阳”"],["l","p07.html","吴声歌曲里的男女赠答"],["l","p08.html","谈《西洲曲》"],["l","p09.html","论蔡琰《悲愤诗》"],["l","p10.html","建安诗人代表曹植（一九二至二三一）"],["l","p11.html","《乐府诗集》作家姓氏考异"],["l","p12.html","七言诗起源新论"],["l","p13.html","关于七言诗起源问题的讨论"],["g","附录"],["l","p14.html","《汉魏六朝诗选》前言"],["l","p15.html","《三曹诗选》前言"],["l","p16.html","关于《孔雀东南飞》疑义"],["g","卷末附文"],["l","p17.html","余冠英先生学术年表"],["l","p18.html","记余冠英先生及其学术"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
