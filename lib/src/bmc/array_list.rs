//! Bounded ArrayList objects constructed by the check. Execute the selected JDK's list
//! methods, including its actual growth policy, array stores and typed toArray. An
//! explicit list model or a gap contract keeps its existing dispatch. An opaque receiver
//! or an unbounded capacity cannot establish a fact about the list's fields.

use super::*;

const LIST: &str = "java/util/ArrayList";
const SUBLIST: &str = "java/util/ArrayList$SubList";
const ITERATOR: &str = "java/util/ArrayList$Itr";
const LIST_ITERATOR: &str = "java/util/ArrayList$ListItr";
const VIEW_ITERATOR: &str = "java/util/ArrayList$SubList$1";
pub(super) const OBJECT_ARRAY: &str = "[Ljava/lang/Object;";

/// Both private storage sentinels must be freshly allocated Object[0]s in the image.
/// One selects default growth, the other growth from an explicitly empty capacity.
pub(super) fn empty_storage(cp: &ClassPath, member: &crate::classfile::MemberRef) -> Option<bool> {
    if member.owner != LIST || member.descriptor != OBJECT_ARRAY { return None; }
    let default = match member.name.as_str() {
        "DEFAULTCAPACITY_EMPTY_ELEMENTDATA" => true,
        "EMPTY_ELEMENTDATA" => false,
        _ => return None,
    };
    let cf = cp.load(LIST).ok()??.class;
    let code = cf.method("<clinit>", "()V")?.code.as_ref()?;
    let insns = code.instructions().ok()?;
    let [(_, Insn::IConst(0)), (_, Insn::ANewArray(a)), (_, Insn::PutStatic(x)),
         (_, Insn::IConst(0)), (_, Insn::ANewArray(b)), (_, Insn::PutStatic(y)), (_, Insn::Return(None))] = insns.as_slice() else { return None };
    let x = cf.pool.member(*x).ok()?;
    let y = cf.pool.member(*y).ok()?;
    (code.exception_table.is_empty() && cf.pool.class_name(*a).ok()? == "java/lang/Object" && cf.pool.class_name(*b).ok()? == "java/lang/Object"
        && [x.owner.as_str(), y.owner.as_str()] == [LIST, LIST] && [x.descriptor.as_str(), y.descriptor.as_str()] == [OBJECT_ARRAY, OBJECT_ARRAY]
        && [x.name.as_str(), y.name.as_str()].contains(&"EMPTY_ELEMENTDATA") && [x.name.as_str(), y.name.as_str()].contains(&"DEFAULTCAPACITY_EMPTY_ELEMENTDATA")).then_some(default)
}

impl Engine<'_> {
    pub(super) fn image_list_call(&mut self, path: &mut Path, o: usize, special: bool, member: &crate::classfile::MemberRef, args: &[Val]) -> Option<Step> {
        if !special && path.objects[o].class == "java/util/Arrays$ArrayList" && !path.objects[o].assumed
            && (member.name.as_str(), member.descriptor.as_str()) == ("isEmpty", "()Z")
            && self.cp.checked_image_class("java/util/Arrays$ArrayList").is_some() {
            let (cf, method) = self.cp.find_method("java/util/Arrays$ArrayList","isEmpty","()Z")?;
            if cf.name == "java/util/AbstractCollection" {
                return Some(self.enter_method(path,&member.owner,cf,method,vec![Val::R(Some(o))]));
            }
        }
        // The Java 8 fixed-size view inherits the iterator instead of defining its own.
        if !special && path.objects[o].class == "java/util/Arrays$ArrayList" && !path.objects[o].assumed
            && (member.name.as_str(), member.descriptor.as_str()) == ("iterator", "()Ljava/util/Iterator;")
            && self.cp.checked_image_class("java/util/Arrays$ArrayList").is_some() {
            let (cf, method) = self.cp.find_method("java/util/Arrays$ArrayList", &member.name, &member.descriptor)?;
            if cf.name == "java/util/AbstractList" && cf.method("<clinit>", "()V").is_none() && method.code.is_some() {
                return Some(self.enter_method(path, &member.owner, cf, method, vec![Val::R(Some(o))]));
            }
        }
        if self.cp.runs_model(LIST) { return None; }
        let class = path.objects[o].class.as_str();
        if !special && !path.objects[o].assumed && self.cp.is_application(class)
            && (member.name.as_str(), member.descriptor.as_str()) == ("add", "(Ljava/lang/Object;)Z") {
            if let Some((declaring, _)) = self.cp.find_method(class, &member.name, &member.descriptor) {
                if declaring.name == "java/util/AbstractList" {
                    let (cf, method) = self.cp.library_image_method(&declaring.name, &member.name, &member.descriptor)?;
                    let mut full = vec![Val::R(Some(o))];
                    full.extend_from_slice(args);
                    return Some(self.enter_method(path, &member.owner, cf, method, full));
                }
            }
        }
        let iterator = matches!(class, ITERATOR | LIST_ITERATOR);
        let view = class == SUBLIST;
        let subclass = !path.objects[o].assumed && self.cp.is_application(class) && self.cp.is_subtype(class, LIST);
        if class != LIST && !subclass && !iterator && !view && class != VIEW_ITERATOR { return None; }
        let (name, descriptor) = (member.name.as_str(), member.descriptor.as_str());
        let super_ctor = special && class == LIST_ITERATOR && member.owner == ITERATOR && name == "<init>";
        let (cf, method) = if subclass {
            let private_list = member.owner == LIST
                && self.cp.library_image_method(LIST, name, descriptor).is_some_and(|(_, m)| m.is_private());
            if private_list {
                self.cp.library_image_method(LIST, name, descriptor)?
            } else {
                let lookup = if special { member.owner.as_str() } else { class };
                let (found, m) = self.cp.find_method(lookup, name, descriptor)?;
                if found.name != LIST && !(found.name == "java/util/AbstractList" && name != "<init>") {
                    return None;
                }
                if name == "<init>" && (!special || member.owner != LIST) {
                    return None;
                }
                self.cp.library_image_method(&found.name, &m.name, &m.descriptor)?
            }
        } else {
            if special && member.owner != class && !super_ctor { return None; }
            let declaring = if special { member.owner.as_str() } else { class };
            self.cp.library_image_method(declaring, name, descriptor).or_else(|| {
                let (cf, m) = self.cp.find_method(class, name, descriptor)?;
                let inherited = ((view || class == LIST && name == "equals") && cf.name == "java/util/AbstractList") || (class == LIST_ITERATOR && cf.name == ITERATOR);
                if !inherited || name == "<init>" { return None; }
                self.cp.library_image_method(&cf.name, &m.name, &m.descriptor)
            })?
        };
        if name == "<init>" {
            if !special { return None; }
            if class != LIST && !subclass {
                let Some(Val::R(Some(backing))) = args.first() else { return None };
                let b = &path.objects[*backing];
                let list_backing = (b.class == LIST || (!b.assumed && self.cp.is_application(&b.class) && self.cp.is_subtype(&b.class, LIST)))
                    && b.fields.contains_key(&self.cp.field_key(&b.class, LIST, "elementData"));
                if !(list_backing || (b.class == SUBLIST && b.fields.contains_key("root"))) {
                    return None;
                }
            }
            if let [Val::I(capacity)] = args {
                // Negative capacities throw in the constructor itself. A successful
                // allocation must fit the checker, just like an ordinary anewarray.
                match self.new_array_cells(path, capacity) {
                    Ok(_) => {}
                    Err(Stop::Unsupported(_)) => return None,
                    Err(stop) => return Some(Err(stop)),
                }
            }
        } else {
            let initialized = if view {
                path.objects[o].fields.contains_key("root")
            } else if class == LIST || subclass {
                path.objects[o].fields.contains_key(&self.cp.field_key(class, LIST, "elementData"))
            } else {
                path.objects[o].fields.contains_key("this$0")
            };
            if !initialized { return None; }
        }
        let mut full = vec![Val::R(Some(o))];
        full.extend_from_slice(args);
        Some(self.enter_method(path, &member.owner, cf, method, full))
    }

    /// Helpers reached from real list bytecode. The JDK performs typed copying using
    /// the actual destination component and System.arraycopy, including partial stores.
    pub(super) fn image_list_static(&mut self, path: &mut Path, caller: &str, m: &crate::classfile::MemberRef, args: &[Val]) -> Option<Step> {
        match (caller, m.owner.as_str(), m.name.as_str(), m.descriptor.as_str(), args) {
            (LIST | SUBLIST, LIST | SUBLIST | "java/util/AbstractList", "subListRangeCheck", "(III)V", _) => {
                let (cf, method) = self.cp.find_method(&m.owner, &m.name, &m.descriptor)?;
                if cf.name != "java/util/AbstractList" || !method.is_static() { return None; }
                let (cf, method) = self.cp.library_image_method(&cf.name, &m.name, &m.descriptor)?;
                Some(self.enter_method(path, &m.owner, cf, method, args.to_vec()))
            }
            (ITERATOR | LIST_ITERATOR | SUBLIST | VIEW_ITERATOR, LIST, "access$000" | "access$100", _, _)
                if !self.cp.runs_model(LIST) => {
                let (cf, method) = self.cp.library_image_method(LIST, &m.name, &m.descriptor)?;
                if !method.is_static() || !method.is_synthetic() { return None; }
                Some(self.enter_method(path, LIST, cf, method, args.to_vec()))
            }
            (LIST, LIST, "calculateCapacity", "([Ljava/lang/Object;I)I", _) => {
                let (cf, method) = self.cp.library_image_method(LIST, &m.name, &m.descriptor)?;
                Some(self.enter_method(path, LIST, cf, method, args.to_vec()))
            }
            (LIST | "java/util/ArrayList$Itr" | SUBLIST | VIEW_ITERATOR, LIST, "elementAt", "([Ljava/lang/Object;I)Ljava/lang/Object;", _)
                if self.cp.library_image_method(LIST, &m.name, &m.descriptor).is_some() => {
                Some(self.call(path, LIST, &m.name, &m.descriptor, args.to_vec()))
            }
            (LIST | SUBLIST, "java/util/Objects", "checkIndex", "(II)I", [Val::I(i), Val::I(n)]) => {
                let inside = self.b.ult(i, n); // n is the initialized list's nonnegative size
                Some(self.branch_throw(path, -inside, "java/lang/IndexOutOfBoundsException", Val::I(i.clone())))
            }
            (LIST | "java/util/Arrays$ArrayList" | "jdk/internal/util/ArraysSupport", _, _, _, _)
                if m.owner != LIST && self.cp.library_image_method(&m.owner, &m.name, &m.descriptor).is_some() => {
                Some(self.call(path, &m.owner, &m.name, &m.descriptor, args.to_vec()))
            }
            _ => None,
        }
    }
}
