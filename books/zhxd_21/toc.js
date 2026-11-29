(function(){var D=[["l","p01.html","孙吴建国及汉末江南的宗部与山越"],["l","p02.html","《晋书·赵至传》中所见的曹魏士家制度"],["l","p03.html","西晋田制试释"],["l","p04.html","魏晋户调制及其演变"],["l","p05.html","九品中正制度试释"],["l","p06.html","晋代北境各族“变乱”的性质及五胡政权在中国的统治"],["l","p07.html","拓跋国家的建立及其封建化"],["l","p08.html","魏周府兵制度辨疑"],["l","p09.html","清谈与清议"],["l","p10.html","魏晋才性论的政治意义"],["l","p11.html","魏晋玄学之形成及其发展"],["l","p12.html","读《抱朴子》推论南北学风的异同"],["l","p13.html","魏晋杂胡考"],["l","p14.html","跋语"],["l","p15.html","唐长孺先生和他的《魏晋南北朝史论丛》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
