#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Weapon { Fists, Katana, Other }
impl Weapon {pub fn armed(self)->bool {self!=Self::Fists}}
