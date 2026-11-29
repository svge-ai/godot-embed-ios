// SIM_METAL: Apple's metal-cpp (metal_cpp.cpp, in Godot's Metal driver) declares every Metal error-domain
// constant, but the iOS Simulator's Metal framework has no Metal IO (MTLIOErrorDomain) and no tensors (MTLTensorDomain),
// so the simulator slice does not link. Godot uses neither; these definitions only satisfy the linker.
#import <Foundation/Foundation.h>
NSString *const MTLIOErrorDomain = @"MTLIOErrorDomain";
NSString *const MTLTensorDomain = @"MTLTensorDomain";
