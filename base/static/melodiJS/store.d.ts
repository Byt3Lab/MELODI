import { MelodiJS, Plugin } from './melodijs.js';
export interface StoreOptions {
    state: (() => Record<string, any>) | Record<string, any>;
    mutations?: Record<string, (state: any, payload?: any) => any>;
    actions?: Record<string, (context: StoreContext, ...args: any[]) => any>;
    getters?: Record<string, (state: any) => any>;
}
export interface StoreContext {
    state: any;
    dispatch: (actionName: string, ...args: any[]) => any;
    commit: (mutationName: string, payload?: any) => any;
}
export declare class MelodiStore implements Plugin {
    private _state;
    private _mutations;
    private _actions;
    private _getters;
    private _computedGetters;
    private _app;
    constructor(options: StoreOptions);
    get state(): any;
    get getters(): Record<string, any>;
    commit(mutationName: string, payload?: any): any;
    dispatch(actionName: string, ...args: any[]): any;
    install(app: MelodiJS): void;
    private _makeReactiveArray;
    private _makeDeepReactive;
}
